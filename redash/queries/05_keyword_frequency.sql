-- ============================================================
-- Redash 쿼리 05: 키워드 빈도 분석 (뉴스 + VOC 통합)
-- 파라미터: {{days}} (기본: 30), {{source_type}} (기본: all) — news | voc | all
-- 파라미터 비어 있어도 동작 (COALESCE 기본값 적용)
-- ============================================================

WITH
-- 파라미터 기본값 처리
params AS (
    SELECT
        COALESCE(NULLIF('{{days}}', '')::INTEGER, 30)         AS days,
        COALESCE(NULLIF('{{source_type}}', ''), 'all')        AS source_type
),
news_kws AS (
    SELECT
        'news'    AS source_type,
        kw.value  AS keyword,
        n.sentiment,
        DATE(n.published_at) AS ref_date
    FROM news_articles n,
         JSONB_ARRAY_ELEMENTS_TEXT(n.keywords) AS kw,
         params p
    WHERE n.published_at >= NOW() - (p.days * INTERVAL '1 day')
      AND p.source_type IN ('news', 'all')
),
voc_kws AS (
    SELECT
        'voc'    AS source_type,
        kw.value AS keyword,
        'negative' AS sentiment,
        v.date   AS ref_date
    FROM voc_daily_stats v,
         JSONB_ARRAY_ELEMENTS_TEXT(v.top_keywords) AS kw,
         params p
    WHERE v.date >= CURRENT_DATE - (p.days * INTERVAL '1 day')
      AND p.source_type IN ('voc', 'all')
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
