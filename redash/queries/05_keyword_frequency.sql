-- ============================================================
-- Redash 쿼리 05: 키워드 빈도 분석 (뉴스 + VOC 통합)
-- 파라미터: {{days}}, {{source_type}} (news | voc | all)
-- ============================================================

WITH news_kws AS (
    SELECT
        'news'    AS source_type,
        kw.value  AS keyword,
        n.sentiment,
        DATE(n.published_at) AS ref_date
    FROM news_articles n,
         JSONB_ARRAY_ELEMENTS_TEXT(n.keywords) AS kw
    WHERE n.published_at >= NOW() - INTERVAL '{{days}} days'
      AND ('{{source_type}}' IN ('news', 'all'))
),
voc_kws AS (
    SELECT
        'voc'    AS source_type,
        kw.value AS keyword,
        'negative' AS sentiment,
        v.date   AS ref_date
    FROM voc_daily_stats v,
         JSONB_ARRAY_ELEMENTS_TEXT(v.top_keywords) AS kw
    WHERE v.date >= CURRENT_DATE - INTERVAL '{{days}} days'
      AND ('{{source_type}}' IN ('voc', 'all'))
),
combined AS (
    SELECT * FROM news_kws
    UNION ALL
    SELECT * FROM voc_kws
)
SELECT
    keyword,
    COUNT(*)                                               AS total_count,
    COUNT(*) FILTER (WHERE source_type = 'news')           AS news_count,
    COUNT(*) FILTER (WHERE source_type = 'voc')            AS voc_count,
    COUNT(*) FILTER (WHERE sentiment = 'positive')         AS pos_count,
    COUNT(*) FILTER (WHERE sentiment = 'negative')         AS neg_count,
    COUNT(*) FILTER (WHERE sentiment = 'neutral')          AS neu_count,
    ROUND(
        COUNT(*) FILTER (WHERE sentiment = 'negative')::NUMERIC
        / NULLIF(COUNT(*), 0) * 100, 1
    ) AS neg_pct,
    MIN(ref_date) AS first_seen,
    MAX(ref_date) AS last_seen
FROM combined
GROUP BY keyword
HAVING COUNT(*) >= 2
ORDER BY total_count DESC
LIMIT 50;
