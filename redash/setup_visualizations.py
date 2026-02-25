"""
Redash 시각화 + 대시보드 자동 생성 스크립트
실행: python redash/setup_visualizations.py
"""
import requests, time, json

BASE = "http://localhost:5000"
KEY  = "Envm5bqkhOYOn960DePaaAxJWIUbrFeE9huEdMwz"
H    = {"Authorization": f"Key {KEY}", "Content-Type": "application/json"}

def api(method, path, **kwargs):
    r = getattr(requests, method)(f"{BASE}{path}", headers=H, **kwargs)
    if not r.ok:
        print(f"  !! {method.upper()} {path} => {r.status_code}: {r.text[:200]}")
        return {}
    return r.json()

# ─────────────────────────────────────────────────────────────
# STEP 1. 쿼리 실행 (결과 캐싱)
# ─────────────────────────────────────────────────────────────
print("=" * 55)
print("STEP 1. 쿼리 실행")

query_ids = [2, 3, 4, 5, 6]

for qid in query_ids:
    resp = api("post", f"/api/queries/{qid}/results", json={"max_age": 0})
    job  = resp.get("job", {})
    qr   = resp.get("query_result", {})
    if qr:
        rows = len(qr.get("data", {}).get("rows", []))
        print(f"  Q{qid}: 캐시 hit ({rows}행)")
        continue
    job_id = job.get("id")
    print(f"  Q{qid}: 실행 중 (job={job_id})...")
    for _ in range(20):
        time.sleep(1.5)
        st = api("get", f"/api/jobs/{job_id}")
        j  = st.get("job", {})
        if j.get("status") == 3:
            qr_id = j.get("query_result_id")
            qr2   = api("get", f"/api/query_results/{qr_id}")
            rows  = len(qr2.get("query_result", {}).get("data", {}).get("rows", []))
            print(f"         완료 ({rows}행)")
            break
        elif j.get("status") in (4, 5):
            print(f"         에러: {j.get('error', 'unknown')}")
            break
    else:
        print(f"         타임아웃")

# ─────────────────────────────────────────────────────────────
# STEP 2. 시각화 생성
# ─────────────────────────────────────────────────────────────
print()
print("=" * 55)
print("STEP 2. 시각화 생성")

def mkv(query_id, name, vtype, options):
    r = api("post", "/api/visualizations", json={
        "query_id":   query_id,
        "type":       vtype,
        "name":       name,
        "options":    options,
        "description": ""
    })
    vid = r.get("id")
    print(f"  Q{query_id} [{vtype:8s}] {name!r:35s} => viz_id={vid}")
    return vid

# ── Q2: VOC 일별 통계 ─────────────────────────────────────
mkv(2, "RDI 추이 (7일 MA)", "CHART", {
    "globalSeriesType": "line",
    "sortX": True,
    "xAxis": {"type": "-", "labels": {"enabled": True}},
    "yAxis": [{"type": "linear"}],
    "legend": {"enabled": True},
    "columnMapping": {"date": "x", "rdi_score": "y", "rdi_ma7": "y"},
    "seriesOptions": {
        "rdi_score": {"index": 0, "type": "line", "name": "RDI",       "color": "#FF1493", "yAxis": 0},
        "rdi_ma7":   {"index": 1, "type": "line", "name": "7일 MA",    "color": "#FF8C00", "yAxis": 0}
    },
    "missingValuesAsZero": True
})

mkv(2, "VOC 일별 건수", "CHART", {
    "globalSeriesType": "column",
    "sortX": True,
    "xAxis": {"type": "-"},
    "yAxis": [{"type": "linear"}],
    "legend": {"enabled": True},
    "columnMapping": {"date": "x", "voc_count": "y", "negative_count": "y"},
    "seriesOptions": {
        "voc_count":      {"index": 0, "type": "column", "name": "전체 VOC",  "color": "#4A90D9"},
        "negative_count": {"index": 1, "type": "column", "name": "부정 리뷰", "color": "#E53935"}
    },
    "missingValuesAsZero": True
})

mkv(2, "현재 RDI", "COUNTER", {
    "counterColName":    "rdi_score",
    "rowNumber":         1,
    "counterLabel":      "RDI",
    "formatTargetValue": False
})

# ── Q3: 뉴스 감성 트렌드 ──────────────────────────────────
mkv(3, "일별 감성 분포", "CHART", {
    "globalSeriesType": "column",
    "sortX": True,
    "xAxis": {"type": "-"},
    "yAxis": [{"type": "linear"}],
    "series": {"stacking": "normal"},
    "legend": {"enabled": True},
    "columnMapping": {"pub_date": "x", "pos_count": "y", "neg_count": "y", "neu_count": "y"},
    "seriesOptions": {
        "pos_count": {"index": 0, "type": "column", "name": "긍정", "color": "#43A047"},
        "neg_count": {"index": 1, "type": "column", "name": "부정", "color": "#E53935"},
        "neu_count": {"index": 2, "type": "column", "name": "중립", "color": "#9E9E9E"}
    },
    "missingValuesAsZero": True
})

mkv(3, "뉴스 영향도 추이", "CHART", {
    "globalSeriesType": "line",
    "sortX": True,
    "xAxis": {"type": "-"},
    "yAxis": [{"type": "linear"}],
    "legend": {"enabled": True},
    "columnMapping": {"pub_date": "x", "avg_impact": "y", "max_impact": "y"},
    "seriesOptions": {
        "avg_impact": {"index": 0, "type": "line", "name": "평균 영향도", "color": "#FF8C00"},
        "max_impact": {"index": 1, "type": "line", "name": "최고 영향도", "color": "#FF1493"}
    },
    "missingValuesAsZero": True
})

mkv(3, "수집 기사 수", "COUNTER", {
    "counterColName":    "total_articles",
    "rowNumber":         1,
    "counterLabel":      "기사",
    "formatTargetValue": False
})

# ── Q4: 주가 신호 ─────────────────────────────────────────
mkv(4, "티커별 변동률", "CHART", {
    "globalSeriesType": "bar",
    "sortX": False,
    "xAxis": {"type": "category"},
    "yAxis": [{"type": "linear"}],
    "legend": {"enabled": False},
    "columnMapping": {"ticker": "x", "change_pct": "y"},
    "seriesOptions": {
        "change_pct": {"index": 0, "type": "bar", "name": "변동률 (%)", "color": "#4A90D9"}
    },
    "missingValuesAsZero": True
})

mkv(4, "관련 뉴스 수", "CHART", {
    "globalSeriesType": "bar",
    "sortX": False,
    "xAxis": {"type": "category"},
    "yAxis": [{"type": "linear"}],
    "series": {"stacking": "normal"},
    "legend": {"enabled": True},
    "columnMapping": {"ticker": "x", "pos_news": "y", "neg_news": "y"},
    "seriesOptions": {
        "pos_news": {"index": 0, "type": "bar", "name": "긍정 뉴스", "color": "#43A047"},
        "neg_news": {"index": 1, "type": "bar", "name": "부정 뉴스", "color": "#E53935"}
    },
    "missingValuesAsZero": True
})

# ── Q5: 이슈 알림 ─────────────────────────────────────────
mkv(5, "알림 건수", "COUNTER", {
    "counterColName":    "id",
    "rowNumber":         1,
    "counterLabel":      "알림",
    "formatTargetValue": False
})

# ── Q6: 키워드 빈도 ───────────────────────────────────────
mkv(6, "키워드 빈도 TOP 20", "CHART", {
    "globalSeriesType": "bar",
    "sortX": False,
    "xAxis": {"type": "category"},
    "yAxis": [{"type": "linear"}],
    "series": {"stacking": "normal"},
    "legend": {"enabled": True},
    "columnMapping": {"keyword": "x", "news_count": "y", "voc_count": "y"},
    "seriesOptions": {
        "news_count": {"index": 0, "type": "bar", "name": "뉴스",  "color": "#4A90D9"},
        "voc_count":  {"index": 1, "type": "bar", "name": "VOC",   "color": "#FF8C00"}
    },
    "missingValuesAsZero": True
})

# ─────────────────────────────────────────────────────────────
# STEP 3. 대시보드 생성
# ─────────────────────────────────────────────────────────────
print()
print("=" * 55)
print("STEP 3. 대시보드 생성")

dash = api("post", "/api/dashboards", json={"name": "Discovery E-Commerce Intelligence"})
dash_id   = dash.get("id")
dash_slug = dash.get("slug", str(dash_id))
print(f"  id={dash_id}, slug={dash_slug}")

# ─────────────────────────────────────────────────────────────
# STEP 4. viz lookup → 위젯 배치
# ─────────────────────────────────────────────────────────────
print()
print("STEP 4. 위젯 배치")

# Rebuild viz lookup from API
viz_lookup = {}
for qid in query_ids:
    q_detail = api("get", f"/api/queries/{qid}")
    for v in q_detail.get("visualizations", []):
        viz_lookup[(qid, v["name"])] = v["id"]

# (qid, viz_name, col, row, sizeX, sizeY)  — 6열 그리드
LAYOUT = [
    # row 0: KPI 카운터 3개
    (2, "현재 RDI",      0, 0, 2, 4),
    (3, "수집 기사 수",  2, 0, 2, 4),
    (5, "알림 건수",     4, 0, 2, 4),
    # row 1: RDI 라인 (전폭)
    (2, "RDI 추이 (7일 MA)", 0, 4, 6, 8),
    # row 2: VOC 바 + 감성 스택
    (2, "VOC 일별 건수",     0, 12, 3, 8),
    (3, "일별 감성 분포",    3, 12, 3, 8),
    # row 3: 영향도 라인 + 티커 변동률
    (3, "뉴스 영향도 추이",  0, 20, 3, 8),
    (4, "티커별 변동률",     3, 20, 3, 8),
    # row 4: 관련 뉴스 + 키워드 빈도
    (4, "관련 뉴스 수",      0, 28, 3, 8),
    (6, "키워드 빈도 TOP 20", 3, 28, 3, 8),
]

for (qid, vname, col, row, sx, sy) in LAYOUT:
    vid = viz_lookup.get((qid, vname))
    if not vid:
        print(f"  !! 미발견: Q{qid} '{vname}'")
        continue
    w = api("post", "/api/widgets", json={
        "dashboard_id":     dash_id,
        "visualization_id": vid,
        "text":             "",
        "options": {
            "position": {"col": col, "row": row, "sizeX": sx, "sizeY": sy}
        }
    })
    print(f"  위젯: Q{qid} '{vname}' => widget_id={w.get('id')}")

# ─────────────────────────────────────────────────────────────
# STEP 5. 대시보드 발행
# ─────────────────────────────────────────────────────────────
print()
print("STEP 5. 대시보드 발행")
api("post", f"/api/dashboards/{dash_id}", json={"is_draft": False})
pub = api("post", f"/api/dashboards/{dash_slug}/share")
public_url = pub.get("public_url", "(비공개)")
print(f"  내부 URL : http://localhost:5000/dashboard/{dash_slug}")
print(f"  공개 URL : {public_url}")
print()
print("=" * 55)
print("DONE")
