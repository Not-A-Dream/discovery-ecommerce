-- ============================================================
-- Discovery E-Commerce Intelligence - 공유 DB 스키마
-- SQLite(개발) / PostgreSQL(운영) 호환
-- ============================================================

-- ── 뉴스 기사 (news-administor) ───────────────────────────
CREATE TABLE IF NOT EXISTS news_articles (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT    NOT NULL,
    content       TEXT,
    summary       TEXT,
    source        TEXT,
    url           TEXT    UNIQUE,
    published_at  DATETIME,
    sentiment     TEXT    CHECK(sentiment IN ('positive','negative','neutral')),
    sentiment_score REAL  DEFAULT 0.0,  -- 0~1
    impact_score  REAL    DEFAULT 0.0,  -- 4~12 (Purple-Letter 방식)
    keywords      TEXT,                 -- JSON array
    category      TEXT,                 -- stock/voc/general/earnings
    related_ticker TEXT,
    memo          TEXT,                 -- 담당자 메모 (human-in-the-loop)
    is_featured   INTEGER DEFAULT 0,    -- 관리자 선택 여부
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── VOC 일별 집계 (voc-spike) ─────────────────────────────
CREATE TABLE IF NOT EXISTS voc_daily_stats (
    date           DATE    PRIMARY KEY,
    total_reviews  INTEGER DEFAULT 0,
    voc_count      INTEGER DEFAULT 0,   -- rating <= 2
    avg_rating     REAL    DEFAULT 0.0,
    avg_sentiment  REAL    DEFAULT 0.0, -- 0~5
    positive_count INTEGER DEFAULT 0,
    negative_count INTEGER DEFAULT 0,
    neutral_count  INTEGER DEFAULT 0,
    rdi_score      REAL    DEFAULT 0.0, -- 0~100 (Risk Detection Index)
    spike_alert    INTEGER DEFAULT 0,   -- 1=스파이크 감지
    top_keywords   TEXT,                -- JSON array
    created_at     DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── VOC 키워드 (voc-spike) ────────────────────────────────
CREATE TABLE IF NOT EXISTS voc_keywords (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    date       DATE,
    keyword    TEXT,
    count      INTEGER DEFAULT 0,
    sentiment  TEXT,
    platform   TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── 주가 신호 (signal-stock) ──────────────────────────────
CREATE TABLE IF NOT EXISTS stock_signals (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker        TEXT    NOT NULL,
    company_name  TEXT,
    region        TEXT,
    price         REAL,
    prev_price    REAL,
    change_pct    REAL,
    volume        INTEGER,
    market_cap    REAL,
    signal_type   TEXT    CHECK(signal_type IN ('alert_up','alert_down','up','down','neutral')),
    news_count    INTEGER DEFAULT 0,
    recorded_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── 통합 이슈 알림 ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS issue_alerts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_type       TEXT    NOT NULL CHECK(alert_type IN ('news','voc','stock','combined')),
    severity         TEXT    NOT NULL CHECK(severity IN ('high','medium','low')),
    title            TEXT    NOT NULL,
    description      TEXT,
    related_news_ids TEXT,              -- JSON array of news_articles.id
    related_tickers  TEXT,              -- JSON array of ticker strings
    voc_spike_date   DATE,
    rdi_score        REAL,
    stock_change_pct REAL,
    is_read          INTEGER DEFAULT 0,
    is_resolved      INTEGER DEFAULT 0,
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── 담당자 코멘트 ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS alert_comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id   INTEGER REFERENCES issue_alerts(id),
    author     TEXT    DEFAULT '담당자',
    content    TEXT    NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── 인덱스 ────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_news_published   ON news_articles(published_at);
CREATE INDEX IF NOT EXISTS idx_news_ticker      ON news_articles(related_ticker);
CREATE INDEX IF NOT EXISTS idx_news_sentiment   ON news_articles(sentiment);
CREATE INDEX IF NOT EXISTS idx_voc_date         ON voc_daily_stats(date);
CREATE INDEX IF NOT EXISTS idx_voc_spike        ON voc_daily_stats(spike_alert);
CREATE INDEX IF NOT EXISTS idx_stock_ticker     ON stock_signals(ticker);
CREATE INDEX IF NOT EXISTS idx_stock_recorded   ON stock_signals(recorded_at);
CREATE INDEX IF NOT EXISTS idx_alerts_severity  ON issue_alerts(severity);
CREATE INDEX IF NOT EXISTS idx_alerts_type      ON issue_alerts(alert_type);
CREATE INDEX IF NOT EXISTS idx_alerts_read      ON issue_alerts(is_read);
