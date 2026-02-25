-- Discovery 전용 PostgreSQL DB 초기화
-- Redash에서 이 DB를 데이터 소스로 등록

CREATE DATABASE discovery;
CREATE USER discovery_user WITH PASSWORD 'discovery_pass';
GRANT ALL PRIVILEGES ON DATABASE discovery TO discovery_user;

\c discovery;

-- ── 뉴스 기사 ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS news_articles (
    id              SERIAL PRIMARY KEY,
    title           TEXT NOT NULL,
    content         TEXT,
    summary         TEXT,
    source          TEXT,
    url             TEXT UNIQUE,
    published_at    TIMESTAMPTZ,
    sentiment       VARCHAR(10) CHECK(sentiment IN ('positive','negative','neutral')),
    sentiment_score FLOAT DEFAULT 0.0,
    impact_score    FLOAT DEFAULT 0.0,
    keywords        JSONB DEFAULT '[]',
    category        VARCHAR(20),
    related_ticker  TEXT,
    memo            TEXT DEFAULT '',
    is_featured     BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── VOC 일별 집계 ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS voc_daily_stats (
    date            DATE PRIMARY KEY,
    total_reviews   INTEGER DEFAULT 0,
    voc_count       INTEGER DEFAULT 0,
    avg_rating      FLOAT DEFAULT 0.0,
    avg_sentiment   FLOAT DEFAULT 0.0,
    positive_count  INTEGER DEFAULT 0,
    negative_count  INTEGER DEFAULT 0,
    neutral_count   INTEGER DEFAULT 0,
    rdi_score       FLOAT DEFAULT 0.0,
    spike_alert     BOOLEAN DEFAULT FALSE,
    top_keywords    JSONB DEFAULT '[]',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── 주가 신호 ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS stock_signals (
    id              SERIAL PRIMARY KEY,
    ticker          VARCHAR(10) NOT NULL,
    company_name    TEXT,
    region          VARCHAR(5),
    price           FLOAT,
    prev_price      FLOAT,
    change_pct      FLOAT,
    volume          BIGINT,
    market_cap      FLOAT,
    signal_type     VARCHAR(20),
    news_count      INTEGER DEFAULT 0,
    recorded_at     TIMESTAMPTZ DEFAULT NOW()
);

-- ── 통합 이슈 알림 ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS issue_alerts (
    id               SERIAL PRIMARY KEY,
    alert_type       VARCHAR(20) NOT NULL,
    severity         VARCHAR(10) NOT NULL,
    title            TEXT NOT NULL,
    description      TEXT,
    related_news_ids JSONB DEFAULT '[]',
    related_tickers  JSONB DEFAULT '[]',
    voc_spike_date   DATE,
    rdi_score        FLOAT,
    stock_change_pct FLOAT,
    is_read          BOOLEAN DEFAULT FALSE,
    is_resolved      BOOLEAN DEFAULT FALSE,
    created_at       TIMESTAMPTZ DEFAULT NOW()
);

-- ── 담당자 코멘트 ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS alert_comments (
    id         SERIAL PRIMARY KEY,
    alert_id   INTEGER REFERENCES issue_alerts(id),
    author     TEXT DEFAULT '담당자',
    content    TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

GRANT ALL ON ALL TABLES IN SCHEMA public TO discovery_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO discovery_user;
