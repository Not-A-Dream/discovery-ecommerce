-- ============================================================
-- Redash 쿼리 02: 뉴스 감성 트렌드 조회
-- 대시보드: 뉴스 Impact 모니터링
-- 파라미터: {{days}} (기본: 30), {{category}} (기본: 전체), {{ticker}} (기본: 전체)
-- 파라미터 비어 있어도 동작 (COALESCE 기본값 적용)
-- ============================================================

WITH daily_news AS (
    SELECT
        DATE(published_at) AS pub_date,
        COUNT(*) AS total_articles,
        COUNT(*) FILTER (WHERE sentiment = 'positive') AS pos_count,
        COUNT(*) FILTER (WHERE sentiment = 'negative') AS neg_count,
        COUNT(*) FILTER (WHERE sentiment = 'neutral')  AS neu_count,
        ROUND(AVG(impact_score)::NUMERIC, 2)           AS avg_impact,
        ROUND(AVG(sentiment_score)::NUMERIC, 3)        AS avg_sent_score,
        MAX(impact_score)                              AS max_impact
    FROM news_articles
    WHERE
        published_at >= NOW() - (COALESCE(NULLIF('{{days}}', '')::INTEGER, 30) * INTERVAL '1 day')
        AND (NULLIF('{{category}}', '') IS NULL OR '{{category}}' = '전체' OR category = '{{category}}')
        AND (NULLIF('{{ticker}}',   '') IS NULL OR '{{ticker}}'   = '전체' OR related_ticker = '{{ticker}}')
    GROUP BY DATE(published_at)
),
top_articles AS (
    SELECT
        DATE(published_at) AS pub_date,
        JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'id',           id,
                'title',        title,
                'source',       source,
                'sentiment',    sentiment,
                'impact_score', impact_score
            )
            ORDER BY impact_score DESC
        ) FILTER (WHERE ROW_NUMBER() OVER (
            PARTITION BY DATE(published_at)
            ORDER BY impact_score DESC
        ) <= 3) AS top3_articles
    FROM news_articles
    WHERE published_at >= NOW() - (COALESCE(NULLIF('{{days}}', '')::INTEGER, 30) * INTERVAL '1 day')
    GROUP BY DATE(published_at)
)
SELECT
    d.pub_date,
    d.total_articles,
    d.pos_count,
    d.neg_count,
    d.neu_count,
    ROUND((d.pos_count::NUMERIC / NULLIF(d.total_articles,0)) * 100, 1) AS pos_pct,
    ROUND((d.neg_count::NUMERIC / NULLIF(d.total_articles,0)) * 100, 1) AS neg_pct,
    d.avg_impact,
    d.max_impact,
    d.avg_sent_score,
    t.top3_articles
FROM daily_news d
LEFT JOIN top_articles t USING (pub_date)
ORDER BY d.pub_date DESC;
