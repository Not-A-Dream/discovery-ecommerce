"""
기상캐스터형 Weather News 페이지
Discovery E-Commerce Intelligence — 동일 라이트 테마
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import streamlit_shadcn_ui as ui
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

from weather.weather_service import fetch_weather, LOCATIONS
from weather.caster_engine import generate_briefing

# ── 페이지 설정 ────────────────────────────────────────
st.set_page_config(
    page_title="Weather News — Discovery",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS — 기존 Discovery 라이트 테마 통일 ──────────────
st.markdown("""
<style>
.stApp { background-color:#F8FAFC; }
.stApp > header { background-color:#FFFFFF !important; border-bottom:1px solid #E2E8F0; }
[data-testid="stSidebar"] { background-color:#FFFFFF; border-right:1px solid #E2E8F0; }
[data-testid="stSidebar"] .stMarkdown p { color:#475569; }
.block-container { padding:4.5rem 1.5rem 1rem !important; }

/* 섹션 헤더 */
.sec-header {
  border-left:4px solid #00C4C4; background:#F0FFFE;
  color:#0F172A; padding:6px 14px;
  border-radius:0 6px 6px 0; font-weight:700;
  font-size:0.88rem; margin-bottom:10px; letter-spacing:0.01em;
}

/* 브리핑 히어로 카드 */
.brief-card {
  background:linear-gradient(135deg,#0F2D52 0%,#1A4480 100%);
  border-radius:14px; padding:22px 24px;
  color:#FFFFFF; margin-bottom:14px;
  box-shadow:0 4px 16px rgba(0,0,0,0.12);
  position:relative; overflow:hidden;
}
.brief-card-bg {
  position:absolute; width:220px; height:220px;
  background:rgba(0,196,196,0.08); border-radius:50%;
  top:-60px; right:-50px; pointer-events:none;
}
.brief-tag {
  display:inline-block;
  background:rgba(0,196,196,0.25); color:#67E8E8;
  border:1px solid rgba(0,196,196,0.40);
  border-radius:20px; padding:2px 10px;
  font-size:0.65rem; font-weight:700; letter-spacing:0.10em;
  margin-bottom:10px;
}
.brief-headline { font-size:1.15rem; font-weight:700; line-height:1.45; margin-bottom:10px; }
.brief-body p { font-size:0.83rem; color:rgba(255,255,255,0.80); line-height:1.65; margin:4px 0; }
.brief-advisory {
  background:rgba(245,158,11,0.20); border:1px solid rgba(245,158,11,0.35);
  border-radius:8px; padding:8px 12px;
  font-size:0.80rem; color:#FDE68A; margin-top:10px;
}
.conf-row { display:flex; align-items:center; gap:10px; margin-top:14px; }
.conf-bar-wrap { flex:1; height:4px; background:rgba(255,255,255,0.15); border-radius:2px; overflow:hidden; }
.conf-bar-fill { height:100%; border-radius:2px; background:linear-gradient(90deg,#00C4C4,#67E8E8); }
.conf-label { font-size:0.72rem; color:rgba(255,255,255,0.50); white-space:nowrap; }
.unc-badge {
  display:inline-block; border-radius:20px;
  padding:2px 9px; font-size:0.65rem; font-weight:600; letter-spacing:0.06em;
}
.unc-low  { background:rgba(16,185,129,0.20);  color:#10B981; border:1px solid rgba(16,185,129,0.35); }
.unc-mid  { background:rgba(245,158,11,0.20);  color:#F59E0B; border:1px solid rgba(245,158,11,0.35); }
.unc-high { background:rgba(239,68,68,0.20);   color:#EF4444; border:1px solid rgba(239,68,68,0.35); }

/* shadcn metric_card 간격 조정 */
[data-testid="column"] > div { gap:6px; }

/* 예보 행 */
.day-forecast-row {
  display:flex; align-items:center; padding:9px 12px;
  background:#FFFFFF; border:1px solid #E2E8F0;
  border-radius:8px; margin:4px 0;
  box-shadow:0 1px 2px rgba(0,0,0,0.03);
}
.df-label { width:48px; font-weight:600; font-size:0.85rem; color:#0F172A; }
.df-precip { flex:1; font-size:0.78rem; color:#3B82F6; }
.df-min { color:#94A3B8; font-size:0.84rem; margin-right:8px; }
.df-max { color:#0F172A; font-weight:700; font-size:0.84rem; margin-left:8px; }
.df-bar-wrap { width:70px; height:4px; background:#E2E8F0; border-radius:2px; overflow:hidden; }
.df-bar-fill { height:100%; border-radius:2px; }

/* 기압 추세 칩 */
.pt-chip {
  display:inline-block; border-radius:6px;
  padding:2px 7px; font-size:0.75rem; font-weight:600;
}
.pt-rising  { background:#ECFDF5; color:#059669; }
.pt-falling { background:#FEF2F2; color:#DC2626; }
.pt-steady  { background:#F1F5F9; color:#475569; }

/* WeatherKit 설계 패널 */
.design-panel {
  background:#F8FAFC; border:1px solid #E2E8F0;
  border-radius:10px; padding:16px 18px; margin-top:14px;
}

/* 탭 스타일 보정 */
.stTabs [data-baseweb="tab-list"] { gap:4px; }
.stTabs [data-baseweb="tab"] { font-size:0.88rem; }
</style>
""", unsafe_allow_html=True)


# ── 헬퍼 함수 ─────────────────────────────────────────



def _light_layout(fig: go.Figure, height: int = 280) -> None:
    fig.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)",
        plot_bgcolor="rgba(248,250,252,0.6)",
        height=height,
        margin=dict(t=25, b=10, l=10, r=10),
        showlegend=False,
        font=dict(color="#64748B", size=10),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#FFFFFF", font_color="#0F172A", bordercolor="#E2E8F0"),
    )
    for axis in ("xaxis", "xaxis2", "yaxis", "yaxis2", "yaxis3", "yaxis4"):
        fig.update_layout({axis: dict(
            tickfont=dict(color="#94A3B8", size=9),
            gridcolor="#F1F5F9", zeroline=False,
        )})


def _render_brief_hero(brief: dict, city: str) -> None:
    unc     = brief.get("uncertainty", "보통")
    conf    = brief.get("confidence", 70)
    unc_cls = {"낮음": "unc-low", "보통": "unc-mid", "높음": "unc-high"}.get(unc, "unc-mid")
    body_h  = "".join(f"<p>{s}</p>" for s in brief["body"])
    conf_row = (
        f'<div class="conf-row">'
        f'<span class="conf-label">예보 신뢰도</span>'
        f'<div class="conf-bar-wrap"><div class="conf-bar-fill" style="width:{conf}%;"></div></div>'
        f'<span class="conf-label">{conf}%</span>'
        f'<span class="unc-badge {unc_cls}">불확실성 {unc}</span>'
        f'</div>'
    )
    st.markdown(
        f'<div class="brief-card">'
        f'<div class="brief-card-bg"></div>'
        f'<div class="brief-tag">기상 브리핑 · {city}</div>'
        f'<div class="brief-headline">{brief["headline"]}</div>'
        f'<div class="brief-body">{body_h}</div>'
        f'{conf_row}'
        f'</div>',
        unsafe_allow_html=True,
    )


def _render_metrics(w: dict, city: str) -> None:
    p6   = w.get("next6h_precip_max", 0)
    p24  = w.get("next24h_precip_max", 0)
    hum  = w.get("humidity", 0)
    dps  = w.get("dew_point_spread", 10.0)
    pres = w.get("pressure", 1013)
    pt   = w.get("pressure_trend", "steady")
    d3h  = w.get("pressure_delta3h", 0.0)
    wind = w.get("wind_speed", 0)
    rng  = w.get("daily_temp_range", 0)
    pt_label = {"rising": "↑ 상승", "falling": "↓ 하강", "steady": "→ 안정"}.get(pt, "→")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        ui.metric_card("현재 기온", f'{w.get("temp", 0)}°C',
                       f'체감 {w.get("feels_like", 0)}°C', key=f"mc_temp_{city}")
    with c2:
        ui.metric_card("강수확률 6h", f"{p6}%",
                       f"24h 최대 {p24}%", key=f"mc_prec_{city}")
    with c3:
        ui.metric_card("해면기압", f"{pres} hPa",
                       f"{pt_label}  {d3h:+.1f} hPa/3h", key=f"mc_pres_{city}")
    with c4:
        ui.metric_card("습도 / 이슬점", f"{hum}%",
                       f"이슬점 차 {dps}°C", key=f"mc_hum_{city}")

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        ui.metric_card("운량", f'{w.get("cloud_cover", 0)}%',
                       "현재 운량", key=f"mc_cloud_{city}")
    with c6:
        ui.metric_card("풍속", f"{wind} km/h",
                       f'{w.get("wind_dir", "")} 방향', key=f"mc_wind_{city}")
    with c7:
        ui.metric_card("일교차", f"{rng}°C",
                       "크게 벌어짐" if rng >= 12 else "일반 수준", key=f"mc_rng_{city}")
    with c8:
        ui.metric_card("업데이트", f'{w.get("updated_at", "--:--")}',
                       "5분마다 갱신", key=f"mc_upd_{city}")


def _render_hourly_chart(hourly: list[dict]) -> None:
    hours = [h["hour"] for h in hourly[:24]]
    temps = [h["temp"] for h in hourly[:24]]
    prec  = [h["precip_pct"] for h in hourly[:24]]
    pres  = [h["pressure"] for h in hourly[:24]]

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        row_heights=[0.62, 0.38], vertical_spacing=0.08,
        subplot_titles=["기온(°C) & 강수확률(%)", "해면기압(hPa)"],
    )
    fig.add_trace(go.Bar(
        x=hours, y=prec, marker_color="rgba(59,130,246,0.25)",
        name="강수확률", hovertemplate="%{x}: 강수 %{y}%<extra></extra>",
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=hours, y=temps, mode="lines+markers",
        line=dict(color="#00C4C4", width=2.5, shape="spline"),
        marker=dict(size=5, color="#00C4C4"),
        fill="tozeroy", fillcolor="rgba(0,196,196,0.07)",
        name="기온", hovertemplate="%{x}: %{y}°C<extra></extra>",
    ), row=1, col=1)

    fig.add_trace(go.Scatter(
        x=hours, y=pres, mode="lines+markers",
        line=dict(color="#6366F1", width=2.0, shape="spline"),
        marker=dict(size=4, color="#6366F1"),
        name="기압", hovertemplate="%{x}: %{y}hPa<extra></extra>",
    ), row=2, col=1)

    _light_layout(fig, height=380)
    for ann in fig.layout.annotations:
        ann.font.color = "#94A3B8"
        ann.font.size  = 10
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def _render_daily_forecast(daily: list[dict]) -> None:
    if not daily:
        return
    g_min = min(d["temp_min"] for d in daily)
    g_max = max(d["temp_max"] for d in daily)
    span  = max(g_max - g_min, 1)

    rows = []
    for d in daily:
        pp    = d.get("precip_pct", 0)
        pp_h  = f'<span class="df-precip">{pp}%</span>' if pp >= 20 else '<span class="df-precip"></span>'
        cond  = d.get("condition", "")
        left  = max(0, (d["temp_min"] - g_min) / span * 100)
        width = max(6, (d["temp_max"] - d["temp_min"]) / span * 100)
        bar_c = "#F59E0B" if d["temp_max"] >= 25 else "#00C4C4"
        bar_h = (
            f'<div class="df-bar-wrap">'
            f'<div class="df-bar-fill" style="margin-left:{left:.0f}%;width:{width:.0f}%;background:{bar_c};"></div>'
            f'</div>'
        )
        rows.append(
            f'<div class="day-forecast-row">'
            f'<span class="df-label">{d["label"]}</span>'
            f'<span style="width:64px;font-size:0.70rem;color:#64748B;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{cond}</span>'
            f'{pp_h}'
            f'<span class="df-min">{d["temp_min"]}°</span>'
            f'{bar_h}'
            f'<span class="df-max">{d["temp_max"]}°</span>'
            f'</div>'
        )
    st.markdown("".join(rows), unsafe_allow_html=True)


def _render_daily_table(daily: list[dict]) -> None:
    df = pd.DataFrame([{
        "날짜":      d["label"],
        "날씨":      d.get("condition", ""),
        "최고(°C)":  d["temp_max"],
        "최저(°C)":  d["temp_min"],
        "강수확률":  f"{d['precip_pct']}%",
        "기압(hPa)": d.get("pressure") or "–",
    } for d in daily])
    st.dataframe(
        df, use_container_width=True, hide_index=True,
        column_config={
            "날씨":     st.column_config.TextColumn(width="small"),
            "강수확률": st.column_config.TextColumn(width="small"),
        },
    )


def _render_location(loc: dict) -> None:
    city = loc["city"]
    with st.spinner(f"{city} 날씨 조회 중…"):
        w = fetch_weather(lat=loc["lat"], lon=loc["lon"], city=city)

    if w.get("_is_mock"):
        st.caption("Open-Meteo API 연결 불가 — 샘플 데이터")

    brief  = generate_briefing(w)
    hourly = w.get("hourly", [])
    daily  = w.get("daily",  [])

    # ── 브리핑 히어로 + 어드바이저리 + 정량 지표 ──────────
    _render_brief_hero(brief, city)
    if brief.get("advisory"):
        ui.alert(title="주의사항", description=brief["advisory"], key=f"adv_{city}")
    _render_metrics(w, city)

    # ── 시간별 차트 + 7일 예보 (좌우 분할) ───────────────
    col_chart, col_daily = st.columns([3, 2], gap="large")

    with col_chart:
        st.markdown('<div class="sec-header">24시간 기온 · 강수확률 · 기압 추이</div>',
                    unsafe_allow_html=True)
        if hourly:
            _render_hourly_chart(hourly)

    with col_daily:
        st.markdown('<div class="sec-header">7일 예보</div>', unsafe_allow_html=True)
        _render_daily_forecast(daily)

    # ── 7일 상세 테이블 ──────────────────────────────────
    st.markdown('<div class="sec-header" style="margin-top:16px;">7일 상세 데이터</div>',
                unsafe_allow_html=True)
    _render_daily_table(daily)

    # ── WeatherKit 설계 참고 ─────────────────────────────
    with st.expander("WeatherKit 연동 설계 참고 (개발자용)", expanded=False):
        st.markdown("""
**엔드포인트**
```
GET https://weatherkit.apple.com/api/v1/weather/ko/{lat}/{lon}
    ?dataSets=currentWeather,forecastHourly,forecastDaily
    &timezone=Asia/Seoul
```
**인증 (JWT / ES256)**
```python
import jwt, time
token = jwt.encode({
    "iss": TEAM_ID, "iat": int(time.time()),
    "exp": int(time.time()) + 1800, "sub": BUNDLE_ID,
}, private_key, algorithm="ES256",
   headers={"kid": KEY_ID, "id": f"{TEAM_ID}.{BUNDLE_ID}"})
```
**주요 필드 대응표**

| WeatherKit 필드 | 설명 | Open-Meteo 대응 |
|---|---|---|
| `pressure` | 해면기압 (hPa) | `surface_pressure` |
| `pressureTrend` | rising/falling/steady | 자체 계산 (Δ3h) |
| `temperature` | 기온 (°C) | `temperature_2m` |
| `humidity` | 0~1 | `relative_humidity_2m` |
| `windSpeed` | km/h | `wind_speed_10m` |
| `precipitationChance` | 0~1 | `precipitation_probability` |

**한국 미지원**: `forecastNextHour`(분 단위 강수 nowcast) — 대안: 기상청 동네예보 API

**데이터 파이프라인**
```
[Scheduler 5분] → fetch_weather() → WeatherDB.save_current()
                                  → WeatherDB.save_hourly()
                                  → Streamlit cache (TTL=300s)
```
""")


# ── 사이드바 ───────────────────────────────────────────
with st.sidebar:
    st.markdown("""
<div style="padding:12px 0 8px;">
<div style="font-weight:800;font-size:1.05rem;letter-spacing:-0.01em;">
<span style="color:#00C4C4;">Discovery</span>
<span style="color:#8B5CF6;font-size:0.75rem;font-weight:600;background:#F3E8FF;padding:1px 7px;border-radius:10px;margin-left:6px;">Weather</span>
</div>
<div style="color:#94A3B8;font-size:0.72rem;margin-top:3px;">기상캐스터 뉴스 · Open-Meteo</div>
</div>
""", unsafe_allow_html=True)
    st.divider()
    if ui.button("새로고침", variant="outline", key="wn_refresh"):
        st.cache_data.clear()
        st.rerun()
    st.markdown("""
<div style="font-size:0.75rem;color:#64748B;line-height:2.0;margin-top:8px;">
<div style="color:#00C4C4;font-weight:700;margin-bottom:4px;">데이터 소스</div>
· Open-Meteo (무료, 실시간)<br>
· WeatherKit 설계 기반<br>
· 기압·이슬점·강수확률 정량화<br>
· 규칙 기반 캐스터 코멘트<br>
</div>
<div style="margin-top:12px;font-size:0.72rem;color:#94A3B8;">5분마다 자동 갱신</div>
""", unsafe_allow_html=True)


# ── 메인 헤더 ──────────────────────────────────────────
st.markdown("""
<h1 style="color:#0F172A;font-size:1.6rem;margin-bottom:2px;font-weight:800;">
기상캐스터 뉴스 — Weather News
</h1>
<p style="color:#64748B;font-size:0.8rem;margin-top:0;margin-bottom:16px;">
Open-Meteo 실시간 &nbsp;|&nbsp; WeatherKit 설계 기반 &nbsp;|&nbsp;
기압·습도·이슬점·강수확률 정량 근거 표시
</p>
""", unsafe_allow_html=True)

# ── 도시 탭 ────────────────────────────────────────────
tabs = st.tabs([l["city"] for l in LOCATIONS])
for tab, loc in zip(tabs, LOCATIONS):
    with tab:
        _render_location(loc)
