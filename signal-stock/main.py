"""
signal-stock — 이커머스 주가 신호 수집기
e-commerce-discovery 엔진 기반 확장
APScheduler + yfinance + NewsAPI
"""
import os, sys, json
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pydantic import BaseModel

# Telegram 알림 모듈
_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, _ROOT)
try:
    from utils.notifier import notify_alert
except ImportError:
    def notify_alert(*a, **kw): return False

# 기존 e-commerce-discovery 모듈 재사용
ECOMM_PATH = os.getenv("ECOMM_DISCOVERY_PATH",
    r"C:\Discovery\Ocean\dev\e-commerce-discovery")
if os.path.exists(ECOMM_PATH):
    sys.path.insert(0, ECOMM_PATH)

app = FastAPI(
    title="signal-stock API",
    description="이커머스 주가 신호 수집 및 알림 API",
    version="0.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── 포트폴리오 설정 ────────────────────────────────────────
PORTFOLIO = [
    {"ticker": "AMZN",  "name": "Amazon",        "region": "US"},
    {"ticker": "CPNG",  "name": "Coupang",        "region": "KR"},
    {"ticker": "SHOP",  "name": "Shopify",        "region": "US"},
    {"ticker": "BABA",  "name": "Alibaba",        "region": "CN"},
    {"ticker": "EBAY",  "name": "eBay",           "region": "US"},
    {"ticker": "ETSY",  "name": "Etsy",           "region": "US"},
    {"ticker": "JD",    "name": "JD.com",         "region": "CN"},
    {"ticker": "PDD",   "name": "Temu/PDD",       "region": "CN"},
    {"ticker": "035420.KS", "name": "Naver",      "region": "KR"},
    {"ticker": "035720.KS", "name": "Kakao",      "region": "KR"},
]

# ── 헬스체크 ───────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "signal-stock", "timestamp": datetime.now().isoformat()}

# ── 현재 주가 조회 ─────────────────────────────────────────
@app.get("/api/stocks")
def get_stocks(ticker: Optional[str] = None):
    """최신 주가 신호 반환"""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        from db.manager import get_stock_latest
        df = get_stock_latest()
        if ticker:
            df = df[df["ticker"] == ticker]
        return {"items": df.to_dict(orient="records")}
    except Exception as e:
        return {"items": [], "error": str(e), "note": "DB 미연결"}

# ── 수동 수집 트리거 ───────────────────────────────────────
@app.post("/api/collect/prices")
def trigger_price_collection(bg: BackgroundTasks):
    bg.add_task(_collect_prices)
    return {"status": "collecting", "tickers": [p["ticker"] for p in PORTFOLIO]}

@app.post("/api/collect/news")
def trigger_news_collection(bg: BackgroundTasks, ticker: Optional[str] = None):
    targets = [t for t in PORTFOLIO if t["ticker"] == ticker] if ticker else PORTFOLIO
    bg.add_task(_collect_stock_news, targets)
    return {"status": "collecting", "count": len(targets)}

# ── 수집 로직 ──────────────────────────────────────────────
def _collect_prices():
    """yfinance로 주가 수집 후 DB 저장"""
    try:
        import yfinance as yf
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        from db.manager import get_conn

        for stock in PORTFOLIO:
            try:
                ticker_obj = yf.Ticker(stock["ticker"])
                hist = ticker_obj.history(period="2d")
                if len(hist) < 2:
                    continue
                price      = float(hist["Close"].iloc[-1])
                prev_price = float(hist["Close"].iloc[-2])
                change_pct = (price - prev_price) / prev_price * 100
                volume     = int(hist["Volume"].iloc[-1])

                # 신호 판단
                if abs(change_pct) >= 4.0:
                    sig = "alert_up" if change_pct > 0 else "alert_down"
                elif change_pct > 0.5:
                    sig = "up"
                elif change_pct < -0.5:
                    sig = "down"
                else:
                    sig = "neutral"

                with get_conn() as conn:
                    conn.execute("""
                        INSERT INTO stock_signals
                            (ticker, company_name, region, price, prev_price,
                             change_pct, volume, signal_type)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (stock["ticker"], stock["name"], stock["region"],
                          price, prev_price, change_pct, volume, sig))

                # 급등/급락 시 알림 생성
                if sig in ("alert_up", "alert_down"):
                    _create_stock_alert(stock, price, change_pct, sig)

                print(f"[signal-stock] {stock['ticker']}: {change_pct:+.2f}% ({sig})")

            except Exception as e:
                print(f"[signal-stock] {stock['ticker']} 수집 실패: {e}")

    except ImportError:
        print("[signal-stock] yfinance 미설치 — pip install yfinance")

def _collect_stock_news(targets: list):
    """NewsAPI로 종목별 뉴스 수집"""
    try:
        from newsapi import NewsApiClient
        api = NewsApiClient(api_key=os.getenv("NEWSAPI_KEY", ""))
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        from db.manager import get_conn

        for stock in targets:
            try:
                resp = api.get_everything(
                    q=f"{stock['name']} ecommerce",
                    language="en",
                    sort_by="publishedAt",
                    page_size=5,
                    from_param=(datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d"),
                )
                for art in resp.get("articles", []):
                    with get_conn() as conn:
                        conn.execute("""
                            INSERT OR IGNORE INTO news_articles
                                (title, url, source, published_at, category, related_ticker)
                            VALUES (?, ?, ?, ?, 'stock', ?)
                        """, (art["title"], art["url"],
                              art.get("source", {}).get("name"),
                              art.get("publishedAt"), stock["ticker"]))
            except Exception as e:
                print(f"[signal-stock] 뉴스 수집 실패 {stock['ticker']}: {e}")
    except ImportError:
        print("[signal-stock] newsapi-python 미설치")

def _create_stock_alert(stock: dict, price: float, change_pct: float, sig: str):
    """급등/급락 시 issue_alerts 저장 + Telegram 발송"""
    try:
        from db.manager import insert_alert
        severity  = "high" if abs(change_pct) >= 5 else "medium"
        direction = "급등" if change_pct > 0 else "급락"
        title     = f"{stock['name']} ({stock['ticker']}) 주가 {direction} {abs(change_pct):.1f}%"
        desc      = f"현재가 ${price:.2f} | 변동률 {change_pct:+.2f}%"

        insert_alert({
            "alert_type":      "stock",
            "severity":        severity,
            "title":           title,
            "description":     desc,
            "related_tickers": json.dumps([stock["ticker"]]),
            "stock_change_pct": change_pct,
        })
        notify_alert(
            alert_type="stock", severity=severity,
            title=title, description=desc,
            extras={
                "현재가":  f"${price:.2f}",
                "변동률":  f"{change_pct:+.2f}%",
                "지역":   stock.get("region", "-"),
            },
        )
        print(f"[signal-stock] 알림 생성 + Telegram 발송: {title}")
    except Exception as e:
        print(f"[signal-stock] 알림 생성 실패: {e}")

# ── 스케줄러 ───────────────────────────────────────────────
scheduler = AsyncIOScheduler(timezone="Asia/Seoul")

@app.on_event("startup")
async def start_scheduler():
    # 07:00, 16:00 KST 주가 수집
    scheduler.add_job(_collect_prices, "cron", hour="7,16", minute=0, id="prices")
    # 08:00, 17:00 KST 뉴스 수집
    scheduler.add_job(lambda: _collect_stock_news(PORTFOLIO),
                      "cron", hour="8,17", minute=0, id="news")
    scheduler.start()
    print("[signal-stock] 스케줄러 시작 (07:00/16:00 주가, 08:00/17:00 뉴스)")

@app.on_event("shutdown")
async def stop_scheduler():
    scheduler.shutdown()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("SIGNAL_STOCK_PORT", 8001)))
