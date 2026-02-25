"""
Discovery E-Commerce Intelligence — DB 데이터 로더
sample_data.py와 동일한 인터페이스
SQLite(개발) · PostgreSQL(운영) 자동 전환
DB가 비어있거나 연결 불가 시 sample_data로 자동 폴백
"""
import os, sys, json
from pathlib import Path
import pandas as pd

# ── 경로 설정 (db/manager.py 접근) ────────────────────────
_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_ROOT))


def _count(table: str) -> int:
    """테이블 row 수 반환 (실패 시 0)"""
    try:
        from db.manager import query_df
        return int(query_df(f"SELECT COUNT(*) AS cnt FROM {table}")["cnt"].iloc[0])
    except Exception:
        return 0


# ── ① 감성 타임라인 ────────────────────────────────────────
def load_sentiment_timeline(days: int = 30) -> pd.DataFrame:
    """
    voc_daily_stats → 감성 타임라인
    sample_data.generate_sentiment_timeline() 대체
    반환 컬럼: date, positive, negative, neutral, total, sentiment_score, rdi_score, spike_alert
    """
    try:
        from db.manager import get_voc_timeline
        df = get_voc_timeline(days)
        if df.empty:
            raise ValueError("DB 데이터 없음")

        df = df.rename(columns={
            "positive_count": "positive",
            "negative_count": "negative",
            "neutral_count":  "neutral",
            "total_reviews":  "total",
            "avg_sentiment":  "sentiment_score",
        })
        for col in ["positive", "negative", "neutral", "total", "sentiment_score",
                    "rdi_score", "spike_alert"]:
            if col not in df.columns:
                df[col] = 0
        return df[["date", "positive", "negative", "neutral",
                   "total", "sentiment_score", "rdi_score", "spike_alert"]]

    except Exception as e:
        print(f"[db_data] timeline 폴백 → sample_data ({e})")
        from data.sample_data import generate_sentiment_timeline
        return generate_sentiment_timeline(days)


# ── ② 뉴스 기사 ────────────────────────────────────────────
def load_news_articles(n: int = 60) -> pd.DataFrame:
    """
    news_articles → 뉴스 기사
    sample_data.generate_news_articles() 대체
    """
    try:
        from db.manager import query_df
        df = query_df(
            "SELECT * FROM news_articles ORDER BY published_at DESC LIMIT ?", (n,)
        )
        if df.empty:
            raise ValueError("DB 데이터 없음")

        # keywords: JSON 문자열 → 리스트
        if "keywords" in df.columns:
            df["keywords"] = df["keywords"].apply(
                lambda x: json.loads(x)
                if isinstance(x, str) and x.strip().startswith("[") else
                (x if isinstance(x, list) else [])
            )
        # memo 누락 방어
        if "memo" not in df.columns:
            df["memo"] = ""
        return df

    except Exception as e:
        print(f"[db_data] news 폴백 → sample_data ({e})")
        from data.sample_data import generate_news_articles
        return generate_news_articles(n)


# ── ③ VOC 일별 통계 ────────────────────────────────────────
def load_voc_daily_stats(days: int = 30) -> pd.DataFrame:
    """
    voc_daily_stats → VOC 통계
    sample_data.generate_voc_daily_stats() 대체
    """
    try:
        from db.manager import get_voc_timeline
        df = get_voc_timeline(days)
        if df.empty:
            raise ValueError("DB 데이터 없음")

        if "top_keywords" not in df.columns:
            df["top_keywords"] = "[]"
        return df

    except Exception as e:
        print(f"[db_data] voc 폴백 → sample_data ({e})")
        from data.sample_data import generate_voc_daily_stats
        return generate_voc_daily_stats(days)


# ── ④ 주가 데이터 ──────────────────────────────────────────
def load_stock_data() -> pd.DataFrame:
    """
    stock_signals → 최신 주가 신호
    sample_data.generate_stock_data() 대체
    """
    try:
        from db.manager import get_stock_latest
        df = get_stock_latest()
        if df.empty:
            raise ValueError("DB 데이터 없음")

        # company_name → name 매핑
        if "company_name" in df.columns and "name" not in df.columns:
            df = df.rename(columns={"company_name": "name"})
        # 누락 컬럼 보정
        for col in ["name", "region", "price", "prev_price", "change_pct",
                    "signal_type", "market_cap", "news_count"]:
            if col not in df.columns:
                df[col] = None
        return df

    except Exception as e:
        print(f"[db_data] stock 폴백 → sample_data ({e})")
        from data.sample_data import generate_stock_data
        return generate_stock_data()


# ── ⑤ 이슈 알림 ───────────────────────────────────────────
def load_issue_alerts(limit: int = 20) -> list:
    """
    issue_alerts → 알림 목록
    sample_data.generate_issue_alerts() 대체
    """
    try:
        from db.manager import get_recent_alerts
        df = get_recent_alerts(limit)
        if df.empty:
            raise ValueError("DB 데이터 없음")

        records = df.to_dict(orient="records")
        for r in records:
            # JSON 필드 파싱
            for field in ("related_news_ids", "related_tickers"):
                v = r.get(field)
                if isinstance(v, str):
                    try:
                        r[field] = json.loads(v)
                    except Exception:
                        r[field] = []
                elif v is None:
                    r[field] = []
            # date 컬럼 통일 (Streamlit 페이지가 "date" 키 사용)
            if "date" not in r:
                r["date"] = r.get("created_at", "")
        return records

    except Exception as e:
        print(f"[db_data] alerts 폴백 → sample_data ({e})")
        from data.sample_data import generate_issue_alerts
        return generate_issue_alerts()
