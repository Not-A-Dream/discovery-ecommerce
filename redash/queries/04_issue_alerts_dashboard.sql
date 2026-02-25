-- ============================================================
-- Redash 쿼리 04: 통합 이슈 알림 대시보드
-- 클릭 시 관련 뉴스·VOC 연계 조회
-- 파라미터: {{severity}} (기본: 전체), {{alert_type}} (기본: 전체), {{days}} (기본: 7)
-- 파라미터 비어 있어도 동작 (COALESCE 기본값 적용)
-- ============================================================

SELECT
    a.id,
    a.alert_type,
    a.severity,
    a.title,
    a.description,
    a.related_news_ids,
    a.related_tickers,
    a.voc_spike_date,
    ROUND(a.rdi_score::NUMERIC, 1)        AS rdi_score,
    ROUND(a.stock_change_pct::NUMERIC, 2) AS stock_change_pct,
    a.is_read,
    a.is_resolved,
    a.created_at,

    -- 코멘트 수
    (SELECT COUNT(*) FROM alert_comments c WHERE c.alert_id = a.id) AS comment_count,

    -- 최신 코멘트
    (SELECT c.content FROM alert_comments c
     WHERE c.alert_id = a.id ORDER BY c.created_at DESC LIMIT 1) AS latest_comment,

    -- 연관 뉴스 요약 (JSON 기반)
    (
        SELECT JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'title',     n.title,
                'source',    n.source,
                'sentiment', n.sentiment,
                'impact',    n.impact_score,
                'url',       n.url
            )
        )
        FROM news_articles n
        WHERE n.id = ANY(
            SELECT JSONB_ARRAY_ELEMENTS_TEXT(a.related_news_ids)::INTEGER
        )
    ) AS related_news_detail,

    -- 시간 경과
    EXTRACT(HOUR FROM NOW() - a.created_at)::INTEGER AS hours_ago

FROM issue_alerts a
WHERE
    a.created_at >= NOW() - (COALESCE(NULLIF('{{days}}', '')::INTEGER, 7) * INTERVAL '1 day')
    AND (NULLIF('{{severity}}',   '') IS NULL OR '{{severity}}'   = '전체' OR a.severity   = '{{severity}}')
    AND (NULLIF('{{alert_type}}', '') IS NULL OR '{{alert_type}}' = '전체' OR a.alert_type = '{{alert_type}}')
ORDER BY
    CASE a.severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
    a.created_at DESC;
