"""
Discovery E-Commerce Intelligence - 공유 DB 매니저
SQLite(개발) / PostgreSQL(운영) 자동 전환
insert_alert(): PostgreSQL 우선 시도 → SQLite 폴백
"""
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from typing import Optional
import pandas as pd

# ── 환경 설정 ──────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
except ImportError:
    pass

_DB_PATH = os.getenv("SQLITE_PATH", str(Path(__file__).parent / "discovery.db"))
_PG_URL  = os.getenv("DATABASE_URL", "")   # postgresql://user:pass@host/db

# PostgreSQL 개별 설정 (DATABASE_URL 미설정 시 자동 조합)
_PG_HOST = os.getenv("POSTGRES_HOST", "")
_PG_PORT = int(os.getenv("POSTGRES_PORT", 5432))
_PG_DB   = os.getenv("POSTGRES_DB",   "discovery")
_PG_USER = os.getenv("POSTGRES_USER", "discovery_user")
_PG_PASS = os.getenv("POSTGRES_PASSWORD", "")


def _pg_available() -> bool:
    """PostgreSQL 연결 설정 존재 여부"""
    return bool(_PG_URL or _PG_HOST)


def get_engine():
    """SQLAlchemy 엔진 반환 (SQLite 또는 PostgreSQL)"""
    try:
        from sqlalchemy import create_engine
        if _PG_URL:
            return create_engine(_PG_URL)
        return create_engine(f"sqlite:///{_DB_PATH}", connect_args={"check_same_thread": False})
    except ImportError:
        return None


@contextmanager
def get_conn():
    """sqlite3 직접 연결 컨텍스트 매니저"""
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def get_pg_conn():
    """
    PostgreSQL psycopg2 연결 컨텍스트 매니저.
    DATABASE_URL 또는 POSTGRES_HOST/DB/USER/PASSWORD 환경변수 사용.
    """
    import psycopg2
    dsn = _PG_URL or (
        f"host={_PG_HOST} port={_PG_PORT} dbname={_PG_DB} "
        f"user={_PG_USER} password={_PG_PASS}"
    )
    conn = psycopg2.connect(dsn)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(schema_path: Optional[str] = None):
    """스키마 초기화"""
    if schema_path is None:
        schema_path = Path(__file__).parent / "schema.sql"
    with open(schema_path, "r", encoding="utf-8") as f:
        sql = f.read()
    with get_conn() as conn:
        conn.executescript(sql)
    print(f"[DB] 초기화 완료: {_DB_PATH}")


# ── 공통 쿼리 함수 ─────────────────────────────────────────

def query_df(sql: str, params=()) -> pd.DataFrame:
    """SQL 결과를 DataFrame으로 반환"""
    with get_conn() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def get_recent_alerts(limit: int = 20) -> pd.DataFrame:
    return query_df(
        "SELECT * FROM issue_alerts ORDER BY created_at DESC LIMIT ?", (limit,)
    )


def get_voc_timeline(days: int = 30) -> pd.DataFrame:
    return query_df(
        """SELECT date, total_reviews, voc_count, avg_sentiment,
                  positive_count, negative_count, neutral_count,
                  rdi_score, spike_alert
           FROM voc_daily_stats
           WHERE date >= date('now', ?)
           ORDER BY date""",
        (f"-{days} days",)
    )


def get_news_by_ids(ids: list) -> pd.DataFrame:
    if not ids:
        return pd.DataFrame()
    placeholders = ",".join("?" * len(ids))
    return query_df(
        f"SELECT * FROM news_articles WHERE id IN ({placeholders})", tuple(ids)
    )


def get_stock_latest() -> pd.DataFrame:
    return query_df(
        """SELECT ticker, company_name, region, price, change_pct, signal_type,
                  MAX(recorded_at) as recorded_at
           FROM stock_signals
           GROUP BY ticker
           ORDER BY ABS(change_pct) DESC"""
    )


def upsert_voc_daily(row: dict):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO voc_daily_stats
                (date, total_reviews, voc_count, avg_rating, avg_sentiment,
                 positive_count, negative_count, neutral_count, rdi_score, spike_alert, top_keywords)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                total_reviews=excluded.total_reviews,
                voc_count=excluded.voc_count,
                rdi_score=excluded.rdi_score,
                spike_alert=excluded.spike_alert
        """, (
            row["date"], row["total_reviews"], row["voc_count"],
            row.get("avg_rating", 0), row.get("avg_sentiment", 0),
            row.get("positive_count", 0), row.get("negative_count", 0),
            row.get("neutral_count", 0), row.get("rdi_score", 0),
            row.get("spike_alert", 0), row.get("top_keywords", "[]")
        ))


def insert_alert(alert: dict) -> int:
    """
    issue_alerts 삽입.
    PostgreSQL 환경변수 설정 시 PostgreSQL 우선 저장 (Redash 즉시 반영).
    미설정 시 SQLite 폴백.
    """
    _vals = (
        alert["alert_type"], alert["severity"], alert["title"],
        alert.get("description", ""), alert.get("related_news_ids", "[]"),
        alert.get("related_tickers", "[]"), alert.get("voc_spike_date"),
        alert.get("rdi_score"), alert.get("stock_change_pct"),
    )

    # ── PostgreSQL 우선 시도 ────────────────────────────────
    if _pg_available():
        try:
            with get_pg_conn() as conn:
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO issue_alerts
                        (alert_type, severity, title, description,
                         related_news_ids, related_tickers, voc_spike_date,
                         rdi_score, stock_change_pct)
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s)
                    RETURNING id
                """, _vals)
                row_id = cur.fetchone()[0]
                print(f"[DB] PostgreSQL insert_alert 완료: id={row_id}")
                return row_id
        except Exception as e:
            print(f"[DB] PostgreSQL insert_alert 실패, SQLite 폴백: {e}")

    # ── SQLite 폴백 ────────────────────────────────────────
    with get_conn() as conn:
        cur = conn.execute("""
            INSERT INTO issue_alerts
                (alert_type, severity, title, description,
                 related_news_ids, related_tickers, voc_spike_date,
                 rdi_score, stock_change_pct)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, _vals)
        return cur.lastrowid


if __name__ == "__main__":
    init_db()
