"""
샘플 데이터 생성기
실제 DB 연결 전 대시보드 시연용 / 개발용 데이터
기업 내부 리뷰 데이터 미보유 시에도 즉시 실행 가능
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import json

random.seed(42)
np.random.seed(42)

# ── 상수 ──────────────────────────────────────────────────
COMPANIES = ["Coupang", "Amazon", "Naver Shopping", "Shopify",
             "Alibaba", "eBay", "Etsy", "Temu/PDD", "Kakao Commerce"]
SOURCES   = ["Reuters", "Bloomberg", "TechCrunch", "WSJ", "한국경제", "매일경제", "이데일리", "Yonhap"]
HEADLINES = [
    "{company} 분기 실적 예상치 상회 - 주가 급등",
    "{company} AI 쇼핑 어시스턴트 전면 도입",
    "{company} 새벽배송 전국 확대 발표",
    "{company} 물류센터 화재로 배송 차질",
    "{company} M&A 루머 - 경쟁사 인수 검토 중",
    "{company} 반품 정책 강화 - 소비자 불만 증가",
    "{company} 해외 시장 진출 계획 공개",
    "{company} 연간 GMV 목표 상향 조정",
    "{company} CEO, 이커머스 시장 전망 인터뷰",
    "{company} 정기구독 서비스 출시",
]
TICKERS = [
    {"ticker": "AMZN",  "name": "Amazon",        "region": "US",    "base": 190.0},
    {"ticker": "CPNG",  "name": "Coupang",        "region": "KR",    "base": 22.5},
    {"ticker": "SHOP",  "name": "Shopify",        "region": "US",    "base": 100.0},
    {"ticker": "BABA",  "name": "Alibaba",        "region": "CN",    "base": 86.0},
    {"ticker": "EBAY",  "name": "eBay",           "region": "US",    "base": 54.0},
    {"ticker": "ETSY",  "name": "Etsy",           "region": "US",    "base": 68.0},
    {"ticker": "JD",    "name": "JD.com",         "region": "CN",    "base": 32.0},
    {"ticker": "PDD",   "name": "Temu/PDD",       "region": "CN",    "base": 145.0},
    {"ticker": "NAVER", "name": "Naver Shopping", "region": "KR",    "base": 195.0},
    {"ticker": "KRKAO", "name": "Kakao Commerce", "region": "KR",    "base": 42.0},
]

# ── 내부 리뷰 샘플 텍스트 (앱스토어·플랫폼 리뷰 형태) ────
_REVIEW_TEMPLATES = {
    "positive": [
        "배송이 정말 빠릅니다. 주문 다음날 도착했어요.",
        "포장이 꼼꼼하고 제품 상태가 아주 좋았습니다.",
        "고객센터 응대가 친절하고 빠르게 해결해줬어요.",
        "가격 대비 품질이 훌륭합니다. 재구매 의사 있어요.",
        "앱 사용이 편리하고 결제도 간편합니다.",
        "새벽배송 덕분에 아침에 신선식품 받았어요. 최고!",
        "반품 처리가 너무 빠르고 환불도 즉시 됐어요.",
        "추천 알고리즘이 정확해서 원하는 상품 잘 찾아요.",
        "로켓배송 정말 믿을 수 있어요. 자주 이용합니다.",
        "구독 혜택이 다양해서 월정액이 아깝지 않습니다.",
    ],
    "negative": [
        "배송이 3일이나 지연됐는데 사전 공지가 없었어요.",
        "제품이 파손된 채로 왔는데 교환 신청이 너무 복잡해요.",
        "고객센터 연결이 안 됩니다. 챗봇만 뺑뺑이 돌아요.",
        "환불 신청했는데 2주가 지나도 처리가 안 됩니다.",
        "사진과 완전히 다른 상품이 왔어요. 가품 의심됩니다.",
        "앱이 자꾸 튕겨서 결제 도중 오류가 납니다.",
        "오배송이 났는데 반품비까지 제가 내야 한다고 하네요.",
        "상품 설명에 없던 추가 비용이 결제 시 붙었어요.",
        "취소 신청했는데 이미 발송됐다며 반품 처리하래요.",
        "포장이 너무 과도해서 환경이 걱정됩니다. 개선 바랍니다.",
    ],
    "neutral": [
        "배송은 보통이고 상품 상태는 괜찮습니다.",
        "가격은 적당한데 배송이 조금 늦었어요.",
        "상품 자체는 좋은데 포장이 조금 아쉽습니다.",
        "기대했던 것과 비슷한 수준입니다. 나쁘지 않아요.",
        "앱 기능은 무난하지만 UI가 개선되면 좋겠습니다.",
        "처음 이용해봤는데 별 문제는 없었습니다.",
        "가격이 타사 대비 소폭 비싼 편이에요.",
        "빠른 배송이지만 포장재가 다소 과했습니다.",
    ],
}

_PLATFORMS = [
    "Google Play", "App Store", "Naver 앱스토어", "원스토어",
    "자사몰", "카카오톡 채널", "네이버 스마트스토어", "쿠팡 앱"
]

_REVIEW_CATEGORIES = ["배송", "CS", "품질", "앱/UI", "결제", "반품/환불"]


def _days_ago(n: int) -> datetime:
    return datetime.now() - timedelta(days=n)


# ── 타임라인 데이터 ────────────────────────────────────────
def generate_sentiment_timeline(days: int = 30) -> pd.DataFrame:
    rows = []
    base_pos = 0.60
    for i in range(days, 0, -1):
        date = _days_ago(i)
        drift = np.random.normal(0, 0.04)
        base_pos = np.clip(base_pos + drift, 0.40, 0.80)
        total   = random.randint(45, 110)
        pos     = int(total * base_pos)
        neg_pct = random.uniform(0.10, 0.25)
        neg     = int(total * neg_pct)
        neu     = total - pos - neg
        score   = round(1 + 4 * base_pos, 2)  # 1~5 scale
        rows.append({
            "date":            date.strftime("%Y-%m-%d"),
            "positive":        max(pos, 0),
            "negative":        max(neg, 0),
            "neutral":         max(neu, 0),
            "total":           total,
            "sentiment_score": score,
        })
    return pd.DataFrame(rows)


# ── 뉴스 기사 ──────────────────────────────────────────────
def generate_news_articles(n: int = 60) -> pd.DataFrame:
    sentiments = ["positive", "negative", "neutral"]
    categories = ["stock", "voc", "general", "earnings", "product"]
    rows = []
    for i in range(n):
        company  = random.choice(COMPANIES)
        ticker_r = random.choice(TICKERS)
        sent     = random.choices(sentiments, weights=[0.58, 0.22, 0.20])[0]
        sent_sc  = round(random.uniform(0.55, 0.99) if sent == "positive"
                         else random.uniform(0.01, 0.35) if sent == "negative"
                         else random.uniform(0.35, 0.65), 3)
        pub_dt   = _days_ago(random.randint(0, 28)) - timedelta(hours=random.randint(0, 22))
        rows.append({
            "id":             i + 1,
            "title":          random.choice(HEADLINES).format(company=company),
            "source":         random.choice(SOURCES),
            "url":            f"https://example.com/news/{i+1}",
            "published_at":   pub_dt.strftime("%Y-%m-%d %H:%M"),
            "sentiment":      sent,
            "sentiment_score": sent_sc,
            "impact_score":   round(random.uniform(4.0, 12.0), 1),
            "keywords":       random.sample(
                ["이커머스", "AI", "성장", "매출", "배송", "고객", "물류",
                 "할인", "구독", "글로벌", "M&A", "경쟁"], 3),
            "category":       random.choice(categories),
            "related_ticker": ticker_r["ticker"],
            "memo":           "",
        })
    df = pd.DataFrame(rows)
    df = df.sort_values("published_at", ascending=False).reset_index(drop=True)
    return df


# ── VOC 일별 통계 ──────────────────────────────────────────
def generate_voc_daily_stats(days: int = 30) -> pd.DataFrame:
    rows = []
    base_rdi = 35.0
    for i in range(days, 0, -1):
        date = _days_ago(i)
        drift = np.random.normal(0, 8)
        base_rdi = np.clip(base_rdi + drift, 10, 95)
        total = random.randint(250, 900)
        voc   = int(total * random.uniform(0.08, 0.20))
        pos   = int(total * random.uniform(0.50, 0.68))
        neu   = total - voc - pos
        rows.append({
            "date":          date.strftime("%Y-%m-%d"),
            "total_reviews": total,
            "voc_count":     voc,
            "avg_rating":    round(random.uniform(3.2, 4.6), 2),
            "avg_sentiment": round(1 + 4 * (pos / total), 2),
            "positive_count": pos,
            "negative_count": voc,
            "neutral_count":  max(neu, 0),
            "rdi_score":     round(base_rdi, 1),
            "spike_alert":   1 if base_rdi > 72 else 0,
            "top_keywords":  json.dumps(
                random.sample(["배송지연", "환불거절", "품질불량", "포장불량",
                               "친절", "빠른배송", "재구매", "가격합리"], 3),
                ensure_ascii=False),
        })
    return pd.DataFrame(rows)


# ── 기업 내부 리뷰 원본 데이터 (샘플) ─────────────────────
def generate_internal_reviews(n: int = 300, days: int = 60) -> pd.DataFrame:
    """
    기업 내부 리뷰 데이터 샘플
    실제 앱스토어/플랫폼 리뷰가 없을 때 사용
    컬럼: review_id, review_date, platform, rating,
          review_text, sentiment, category, is_voc
    """
    rows = []
    weights_by_day = []  # 날짜별 부정 리뷰 비중 (스파이크 시뮬)
    spike_days = random.sample(range(5, days - 5), k=4)  # 스파이크 날짜 4개

    for i in range(n):
        day_offset = random.randint(0, days - 1)
        rev_date   = _days_ago(day_offset)
        platform   = random.choice(_PLATFORMS)
        category   = random.choice(_REVIEW_CATEGORIES)

        # 스파이크 근처 날짜는 부정 비중 증가
        near_spike = any(abs(day_offset - s) <= 2 for s in spike_days)
        if near_spike:
            rating = random.choices([1, 2, 3, 4, 5], weights=[30, 25, 20, 15, 10])[0]
        else:
            rating = random.choices([1, 2, 3, 4, 5], weights=[5, 8, 15, 30, 42])[0]

        if rating <= 2:
            sent = "negative"
            text = random.choice(_REVIEW_TEMPLATES["negative"])
        elif rating >= 4:
            sent = "positive"
            text = random.choice(_REVIEW_TEMPLATES["positive"])
        else:
            sent = "neutral"
            text = random.choice(_REVIEW_TEMPLATES["neutral"])

        rows.append({
            "review_id":   f"REV-{i+1:05d}",
            "review_date": rev_date.strftime("%Y-%m-%d"),
            "platform":    platform,
            "rating":      rating,
            "review_text": text,
            "sentiment":   sent,
            "category":    category,
            "is_voc":      1 if rating <= 2 else 0,
        })

    df = pd.DataFrame(rows).sort_values("review_date", ascending=False)
    return df.reset_index(drop=True)


# ── 플랫폼별 리뷰 집계 ────────────────────────────────────
def generate_platform_summary() -> pd.DataFrame:
    rows = []
    for platform in _PLATFORMS:
        total = random.randint(80, 400)
        voc   = int(total * random.uniform(0.06, 0.22))
        rows.append({
            "platform":   platform,
            "total":      total,
            "voc_count":  voc,
            "voc_rate":   round(voc / total * 100, 1),
            "avg_rating": round(random.uniform(3.0, 4.7), 2),
        })
    return pd.DataFrame(rows).sort_values("voc_rate", ascending=False)


# ── 주가 신호 ──────────────────────────────────────────────
def generate_stock_data() -> pd.DataFrame:
    rows = []
    for t in TICKERS:
        chg = round(np.random.normal(0, 2.5), 2)
        price = round(t["base"] * (1 + chg / 100), 2)
        if abs(chg) > 4.0:
            sig = "alert_up" if chg > 0 else "alert_down"
        elif chg > 0.5:
            sig = "up"
        elif chg < -0.5:
            sig = "down"
        else:
            sig = "neutral"
        rows.append({
            "ticker":       t["ticker"],
            "name":         t["name"],
            "region":       t["region"],
            "price":        price,
            "prev_price":   t["base"],
            "change_pct":   chg,
            "signal_type":  sig,
            "market_cap":   round(price * random.uniform(5, 150) * 1e9, 0),
            "news_count":   random.randint(0, 8),
        })
    df = pd.DataFrame(rows).sort_values("change_pct", key=abs, ascending=False)
    return df.reset_index(drop=True)


# ── 이슈 알림 ──────────────────────────────────────────────
def generate_issue_alerts() -> list[dict]:
    now = datetime.now()
    return [
        {
            "id":               1,
            "alert_type":       "voc",
            "severity":         "high",
            "title":            "Coupang VOC 급증 — 배송 지연·취소 관련",
            "description":      "RDI 89.2 | 7일 내 VOC 스파이크 확률 82% | 지난주 대비 +47%",
            "date":             (now - timedelta(hours=1, minutes=23)).strftime("%Y-%m-%d %H:%M"),
            "related_news_ids": [2, 5, 11],
            "related_tickers":  ["CPNG"],
            "rdi_score":        89.2,
        },
        {
            "id":               2,
            "alert_type":       "stock",
            "severity":         "high",
            "title":            "Temu/PDD 주가 +5.1% 급등",
            "description":      "어닝 서프라이즈 + 한국 직배송 서비스 확대 발표",
            "date":             (now - timedelta(hours=3, minutes=44)).strftime("%Y-%m-%d %H:%M"),
            "related_news_ids": [1, 4, 7],
            "related_tickers":  ["PDD"],
            "rdi_score":        None,
        },
        {
            "id":               3,
            "alert_type":       "news",
            "severity":         "medium",
            "title":            "Amazon Rufus AI — 국내 이커머스 영향 분석 필요",
            "description":      "Impact Score 11.2 | AI 쇼핑 어시스턴트 한국어 지원 발표",
            "date":             (now - timedelta(hours=6, minutes=12)).strftime("%Y-%m-%d %H:%M"),
            "related_news_ids": [3, 8, 14],
            "related_tickers":  ["AMZN", "CPNG", "NAVER"],
            "rdi_score":        None,
        },
        {
            "id":               4,
            "alert_type":       "voc",
            "severity":         "medium",
            "title":            "Naver Shopping 환불 이슈 VOC 증가세",
            "description":      "RDI 68.5 | 3일 연속 증가 | 주요 키워드: 환불거절, 고객센터",
            "date":             (now - timedelta(hours=9, minutes=5)).strftime("%Y-%m-%d %H:%M"),
            "related_news_ids": [6, 9],
            "related_tickers":  ["NAVER"],
            "rdi_score":        68.5,
        },
        {
            "id":               5,
            "alert_type":       "combined",
            "severity":         "medium",
            "title":            "Shopify — 뉴스 긍정 + 주가 상승 복합 신호",
            "description":      "주가 +3.2% | 긍정 뉴스 5건 집중 | AI 결제 기능 출시",
            "date":             (now - timedelta(hours=14, minutes=30)).strftime("%Y-%m-%d %H:%M"),
            "related_news_ids": [10, 12, 15],
            "related_tickers":  ["SHOP"],
            "rdi_score":        None,
        },
    ]
