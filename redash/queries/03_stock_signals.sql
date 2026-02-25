-- ============================================================
-- Redash 쿼리 03: 주가 신호 분석
-- 대시보드: Signal Stock 모니터링
-- 파라미터: {{hours}} (기본: 24), {{signal_type}} (기본: 전체)
-- 파라미터 비어 있어도 동작 (COALESCE 기본값 적용)
-- ============================================================

WITH latest_signals AS (
    SELECT DISTINCT ON (ticker)
        ticker,
        company_name,
        region,
        price,
        prev_price,
        change_pct,
        signal_type,
        news_count,
        market_cap,
        recorded_at
    FROM stock_signals
    ORDER BY ticker, recorded_at DESC
),
alert_signals AS (
    SELECT *
    FROM latest_signals
    WHERE
        (NULLIF('{{signal_type}}', '') IS NULL OR '{{signal_type}}' = '전체' OR signal_type = '{{signal_type}}')
        AND recorded_at >= NOW() - (COALESCE(NULLIF('{{hours}}', '')::INTEGER, 24) * INTERVAL '1 hour')
    ORDER BY ABS(change_pct) DESC
),
related_news_count AS (
    SELECT
        related_ticker AS ticker,
        COUNT(*) AS recent_news_count,
        COUNT(*) FILTER (WHERE sentiment = 'negative') AS neg_news,
        COUNT(*) FILTER (WHERE sentiment = 'positive') AS pos_news,
        MAX(impact_score) AS max_impact
    FROM news_articles
    WHERE published_at >= NOW() - (COALESCE(NULLIF('{{hours}}', '')::INTEGER, 24) * INTERVAL '1 hour')
    GROUP BY related_ticker
)
SELECT
    s.ticker,
    s.company_name,
    s.region,
    ROUND(s.price::NUMERIC, 2)      AS price,
    ROUND(s.change_pct::NUMERIC, 2) AS change_pct,
    s.signal_type,
    ROUND((s.market_cap / 1e9)::NUMERIC, 1) AS market_cap_b,
    s.recorded_at,
    COALESCE(n.recent_news_count, 0) AS related_news,
    COALESCE(n.neg_news, 0)          AS neg_news,
    COALESCE(n.pos_news, 0)          AS pos_news,
    COALESCE(n.max_impact, 0)        AS max_news_impact,

    -- 알림 레벨
    CASE
        WHEN ABS(s.change_pct) >= 5 THEN 'CRITICAL'
        WHEN ABS(s.change_pct) >= 3 THEN 'HIGH'
        WHEN ABS(s.change_pct) >= 1 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS alert_level

FROM alert_signals s
LEFT JOIN related_news_count n ON s.ticker = n.ticker
ORDER BY ABS(s.change_pct) DESC;
