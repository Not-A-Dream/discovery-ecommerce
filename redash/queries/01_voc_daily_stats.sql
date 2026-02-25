-- ============================================================
-- Redash 쿼리 01: VOC 일별 통계 분석
-- 대시보드: VOC 스파이크 모니터링
-- 파라미터: {{start_date}} (기본: 30일 전), {{end_date}} (기본: 오늘)
-- 파라미터 비어 있어도 동작 (COALESCE 기본값 적용)
-- ============================================================

SELECT
    v.date,
    v.total_reviews,
    v.voc_count,
    ROUND((v.voc_count::NUMERIC / NULLIF(v.total_reviews, 0)) * 100, 2) AS voc_rate_pct,
    v.avg_rating,
    ROUND(v.avg_sentiment::NUMERIC, 2) AS avg_sentiment,
    v.positive_count,
    v.negative_count,
    v.neutral_count,
    ROUND(v.rdi_score::NUMERIC, 1) AS rdi_score,
    v.spike_alert,
    v.top_keywords,

    -- 7일 이동평균 RDI
    ROUND(
        AVG(v.rdi_score) OVER (
            ORDER BY v.date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        )::NUMERIC, 1
    ) AS rdi_ma7,

    -- 전일 대비 VOC 변화
    v.voc_count - LAG(v.voc_count) OVER (ORDER BY v.date) AS voc_delta,

    -- 스파이크 이후 며칠째인지
    CASE
        WHEN v.spike_alert THEN 0
        ELSE ROW_NUMBER() OVER (
            PARTITION BY (
                SELECT COUNT(*) FROM voc_daily_stats v2
                WHERE v2.date <= v.date AND v2.spike_alert
            )
            ORDER BY v.date
        )
    END AS days_since_last_spike

FROM voc_daily_stats v
WHERE v.date BETWEEN
    COALESCE(NULLIF('{{start_date}}', '')::DATE, CURRENT_DATE - INTERVAL '30 days')
    AND COALESCE(NULLIF('{{end_date}}', '')::DATE, CURRENT_DATE)
ORDER BY v.date DESC;
