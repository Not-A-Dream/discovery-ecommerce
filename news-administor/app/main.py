"""
news-administor — 뉴스 관리 API 서버
Purple-Letter 엔진 기반 확장
FastAPI + SQLite/PostgreSQL
"""
import os, sys, json
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pydantic import BaseModel

# Telegram 알림 모듈
_ROOT = os.path.join(os.path.dirname(__file__), "../..")
sys.path.insert(0, _ROOT)
try:
    from utils.notifier import notify_alert
except ImportError:
    def notify_alert(*a, **kw): return False

# Purple-Letter 모듈 경로 (기존 프로젝트 재사용)
PURPLE_LETTER_PATH = os.getenv("PURPLE_LETTER_PATH",
    r"C:\Discovery\Land\Purple-Letter")
if os.path.exists(PURPLE_LETTER_PATH):
    sys.path.insert(0, PURPLE_LETTER_PATH)

app = FastAPI(
    title="news-administor API",
    description="Discovery E-Commerce 뉴스 수집·스코어링·관리 API",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 모델 ───────────────────────────────────────────────────
class NewsCreate(BaseModel):
    title: str
    url: str
    content: Optional[str] = None
    source: Optional[str] = None
    published_at: Optional[str] = None
    related_ticker: Optional[str] = None
    category: Optional[str] = "general"
    memo: Optional[str] = ""

class MemoUpdate(BaseModel):
    memo: str
    is_featured: Optional[bool] = False

class AlertCreate(BaseModel):
    alert_type: str
    severity: str
    title: str
    description: Optional[str] = ""
    related_news_ids: Optional[List[int]] = []
    related_tickers: Optional[List[str]] = []

# ── 헬스체크 ───────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "news-administor", "timestamp": datetime.now().isoformat()}

# ── 뉴스 조회 ──────────────────────────────────────────────
@app.get("/api/news")
def get_news(
    sentiment: Optional[str] = None,
    category:  Optional[str] = None,
    ticker:    Optional[str] = None,
    days:      int = 7,
    limit:     int = 50,
    offset:    int = 0,
):
    """
    뉴스 기사 목록 조회
    - sentiment: positive | negative | neutral
    - category: stock | voc | general | earnings | product
    - ticker: AMZN, CPNG 등
    - days: 최근 N일
    """
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
        from db.manager import query_df
        where_clauses = [f"published_at >= datetime('now', '-{days} days')"]
        params = []
        if sentiment:
            where_clauses.append("sentiment = ?")
            params.append(sentiment)
        if category:
            where_clauses.append("category = ?")
            params.append(category)
        if ticker:
            where_clauses.append("related_ticker = ?")
            params.append(ticker)
        where = " AND ".join(where_clauses)
        sql = f"""
            SELECT * FROM news_articles
            WHERE {where}
            ORDER BY published_at DESC
            LIMIT {limit} OFFSET {offset}
        """
        df = query_df(sql, tuple(params))
        return {"total": len(df), "items": df.to_dict(orient="records")}
    except Exception as e:
        return {"error": str(e), "items": [], "note": "DB 미연결 — 샘플 데이터 사용"}

# ── 뉴스 추가 ──────────────────────────────────────────────
@app.post("/api/news", status_code=201)
def create_news(item: NewsCreate, bg: BackgroundTasks):
    """뉴스 수동 추가 + 자동 스코어링"""
    bg.add_task(_score_and_save, item)
    return {"status": "queued", "title": item.title}

def _score_and_save(item: NewsCreate):
    """백그라운드: ImpactScore 계산 후 DB 저장"""
    try:
        from app.scorer import ImpactScorer
        scorer = ImpactScorer()
        score_result = scorer.score(item.title, item.content or "")
    except ImportError:
        # Purple-Letter 없을 때 기본 처리
        score_result = {"impact_score": 6.0, "sentiment": "neutral", "sentiment_score": 0.5}

    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
        from db.manager import get_conn
        with get_conn() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO news_articles
                    (title, url, content, source, published_at, sentiment,
                     sentiment_score, impact_score, category, related_ticker, memo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item.title, item.url, item.content, item.source,
                item.published_at or datetime.now().isoformat(),
                score_result.get("sentiment", "neutral"),
                score_result.get("sentiment_score", 0.5),
                score_result.get("impact_score", 6.0),
                item.category, item.related_ticker, item.memo,
            ))
    except Exception as e:
        print(f"[news-administor] DB 저장 실패: {e}")

# ── 메모 업데이트 ──────────────────────────────────────────
@app.patch("/api/news/{news_id}/memo")
def update_memo(news_id: int, body: MemoUpdate):
    try:
        from db.manager import get_conn
        with get_conn() as conn:
            conn.execute(
                "UPDATE news_articles SET memo=?, is_featured=? WHERE id=?",
                (body.memo, int(body.is_featured), news_id)
            )
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}

# ── 알림 생성 ──────────────────────────────────────────────
@app.post("/api/alerts", status_code=201)
def create_alert(alert: AlertCreate):
    try:
        from db.manager import insert_alert
        aid = insert_alert({
            "alert_type": alert.alert_type,
            "severity":   alert.severity,
            "title":      alert.title,
            "description": alert.description,
            "related_news_ids": json.dumps(alert.related_news_ids),
            "related_tickers":  json.dumps(alert.related_tickers),
        })
        # high / medium 알림은 Telegram 즉시 발송
        if alert.severity in ("high", "medium"):
            notify_alert(
                alert_type=alert.alert_type,
                severity=alert.severity,
                title=alert.title,
                description=alert.description or "",
            )
        return {"status": "created", "id": aid}
    except Exception as e:
        return {"status": "error", "detail": str(e)}

# ── 알림 목록 ──────────────────────────────────────────────
@app.get("/api/alerts")
def get_alerts(unread_only: bool = False, limit: int = 20):
    try:
        from db.manager import get_recent_alerts
        df = get_recent_alerts(limit)
        if unread_only:
            df = df[df["is_read"] == 0]
        return {"items": df.to_dict(orient="records")}
    except Exception as e:
        return {"items": [], "error": str(e)}

# ── RSS 수집 트리거 ────────────────────────────────────────
@app.post("/api/collect/rss")
def trigger_rss(bg: BackgroundTasks, source: str = "all"):
    bg.add_task(_collect_rss, source)
    return {"status": "collecting", "source": source}

def _collect_rss(source: str):
    """RSS/NewsAPI 뉴스 수집 (기존 Purple-Letter scraper 활용)"""
    try:
        from app.scraper import collect_all
        collect_all(source=source)
        print(f"[news-administor] RSS 수집 완료: {source}")
    except ImportError:
        print("[news-administor] scraper 모듈 없음 — Purple-Letter 경로 확인 필요")

# ── 스케줄러 ───────────────────────────────────────────────
_scheduler = AsyncIOScheduler(timezone="Asia/Seoul")

def _scheduled_collect():
    """5분마다 뉴스 수집 (RSS + NewsAPI)"""
    _collect_rss("all")
    _collect_newsapi()

def _collect_newsapi():
    """NewsAPI 직접 수집 (Purple-Letter 없을 때 폴백)"""
    try:
        from newsapi import NewsApiClient
        api = NewsApiClient(api_key=os.getenv("NEWSAPI_KEY", ""))
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
        from db.manager import get_conn, insert_alert

        # 부정 키워드 — 제목 포함 시 고영향 판정
        _NEG_KW = ["급락", "폭락", "리콜", "소비자불만", "이슈", "사태",
                   "피해", "사기", "배송지연", "집단소송", "과징금", "적자"]

        keywords = ["ecommerce", "쿠팡", "Amazon", "Coupang", "online shopping"]
        for kw in keywords:
            try:
                resp = api.get_everything(
                    q=kw, language="ko" if "쿠팡" in kw else "en",
                    sort_by="publishedAt", page_size=5,
                    from_param=(datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d"),
                )
                for art in resp.get("articles", []):
                    title = art.get("title") or ""
                    url   = art.get("url")   or ""

                    # 고영향 판정: 부정 키워드 포함 여부
                    is_negative = any(neg in title for neg in _NEG_KW)
                    sentiment   = "negative" if is_negative else "neutral"
                    impact      = 0.85 if is_negative else 0.5

                    with get_conn() as conn:
                        conn.execute("""
                            INSERT OR IGNORE INTO news_articles
                                (title, url, source, published_at, category,
                                 sentiment, sentiment_score, impact_score)
                            VALUES (?, ?, ?, ?, 'general', ?, ?, ?)
                        """, (
                            title, url,
                            art.get("source", {}).get("name"),
                            art.get("publishedAt"),
                            sentiment, impact, impact,
                        ))

                    # 고영향 부정 뉴스 → issue_alerts + Telegram
                    if is_negative and impact >= 0.8:
                        try:
                            insert_alert({
                                "alert_type": "news",
                                "severity":   "high",
                                "title":      f"[고영향 뉴스] {title[:60]}",
                                "description": f"출처: {art.get('source', {}).get('name', '?')} | 키워드: {kw}",
                                "related_news_ids": "[]",
                                "related_tickers":  "[]",
                            })
                            notify_alert(
                                alert_type="news", severity="high",
                                title=f"[고영향 뉴스] {title[:60]}",
                                description=f"출처: {art.get('source', {}).get('name', '?')}",
                                extras={"키워드": kw, "감성": "부정"},
                            )
                        except Exception as ae:
                            print(f"[news-administor] 고영향 알림 생성 실패: {ae}")

            except Exception as e:
                print(f"[news-administor] NewsAPI '{kw}' 수집 실패: {e}")
    except ImportError:
        print("[news-administor] newsapi-python 미설치")

@app.on_event("startup")
async def start_scheduler():
    _scheduler.add_job(
        _scheduled_collect, "interval", minutes=5, id="news_collect",
        max_instances=1, coalesce=True,
    )
    _scheduler.start()
    print("[news-administor] 스케줄러 시작 (5분 간격 뉴스 수집)")

@app.on_event("shutdown")
async def stop_scheduler():
    _scheduler.shutdown()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("NEWS_ADMIN_PORT", 8000)))
