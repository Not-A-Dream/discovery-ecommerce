"""
아이폰 날씨 앱 스타일 Weather Card 컴포넌트
app.py 최상단에서 render_weather_card() 호출 → iPhone 감성 날씨 섹션 렌더링
"""
from __future__ import annotations

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from weather.weather_service import fetch_weather
from weather.caster_engine import generate_briefing

# ── 색상 팔레트 (아이폰 날씨 앱 참조) ─────────────────
_BG_TOP    = "#1a3a6c"
_BG_MID    = "#1e4d8c"
_BG_BOT    = "#2d6ab0"
_GLASS     = "rgba(255,255,255,0.12)"
_GLASS_BDR = "rgba(255,255,255,0.22)"
_TEXT_W    = "rgba(255,255,255,0.95)"
_TEXT_DIM  = "rgba(255,255,255,0.65)"
_PRECIP_C  = "rgba(120,200,255,0.80)"


@st.cache_data(ttl=300, show_spinner=False)
def _load_weather(city: str, lat: float, lon: float) -> dict:
    return fetch_weather(lat=lat, lon=lon, city=city)


def render_weather_card(
    city: str = "서울",
    lat: float = 37.5665,
    lon: float = 126.9780,
) -> None:
    """아이폰 날씨 앱 스타일 전체 섹션을 Streamlit에 렌더링."""

    w       = _load_weather(city, lat, lon)
    brief   = generate_briefing(w)
    hourly  = w.get("hourly", [])
    daily   = w.get("daily", [])

    is_mock = w.get("_is_mock", False)

    # ── CSS (weather 전용, 아이폰 느낌) ──────────────────
    st.markdown("""
    <style>
    .wx-wrap {
        background: linear-gradient(175deg, #1a3a6c 0%, #1e4d8c 45%, #2d6ab0 100%);
        border-radius: 22px;
        padding: 28px 28px 20px 28px;
        position: relative;
        overflow: hidden;
        margin-bottom: 20px;
        box-shadow: 0 8px 32px rgba(0,0,0,0.35);
    }
    .wx-blur1 {
        position:absolute; width:260px; height:260px;
        background:rgba(255,255,255,0.04); border-radius:50%;
        top:-80px; left:-60px; pointer-events:none;
    }
    .wx-blur2 {
        position:absolute; width:180px; height:180px;
        background:rgba(255,255,255,0.03); border-radius:50%;
        bottom:-40px; right:-30px; pointer-events:none;
    }
    .wx-city {
        font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Helvetica Neue",sans-serif;
        font-size:1.55rem; font-weight:300; letter-spacing:0.06em;
        color:rgba(255,255,255,0.95); text-align:center; margin-bottom:0;
    }
    .wx-temp {
        font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Helvetica Neue",sans-serif;
        font-size:5.2rem; font-weight:200; line-height:1.0;
        color:#FFFFFF; text-align:center; margin:6px 0 2px 0;
        letter-spacing:-3px;
    }
    .wx-cond {
        font-size:1.05rem; color:rgba(255,255,255,0.78);
        text-align:center; margin:0;
    }
    .wx-hilow {
        font-size:0.92rem; color:rgba(255,255,255,0.65);
        text-align:center; margin-top:4px;
    }
    .wx-sep {
        border:none; border-top:1px solid rgba(255,255,255,0.18);
        margin:18px 0 14px 0;
    }
    /* 유리카드 */
    .glass-card {
        background:rgba(255,255,255,0.11);
        backdrop-filter:blur(12px);
        -webkit-backdrop-filter:blur(12px);
        border:1px solid rgba(255,255,255,0.20);
        border-radius:16px;
        padding:14px 16px;
        margin-bottom:12px;
    }
    .glass-label {
        font-size:0.67rem; font-weight:600;
        letter-spacing:0.10em; text-transform:uppercase;
        color:rgba(255,255,255,0.55); margin-bottom:6px;
    }
    /* 일별 예보 행 */
    .day-row {
        display:flex; align-items:center;
        padding:9px 0;
        border-bottom:1px solid rgba(255,255,255,0.12);
        font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display",sans-serif;
    }
    .day-row:last-child { border-bottom:none; }
    .day-label { width:52px; color:rgba(255,255,255,0.85); font-size:0.93rem; }
    .day-emoji { font-size:1.15rem; margin:0 10px; }
    .day-precip { flex:1; color:rgba(120,200,255,0.85); font-size:0.78rem; font-weight:500; }
    .day-min { color:rgba(255,255,255,0.45); font-size:0.88rem; margin-right:8px; }
    .day-max { color:rgba(255,255,255,0.90); font-size:0.88rem; margin-left:8px; }
    .range-bar-wrap {
        width:72px; height:4px;
        background:rgba(255,255,255,0.18); border-radius:2px;
        overflow:hidden;
    }
    .range-bar-fill {
        height:100%;
        border-radius:2px;
    }
    /* 데이터 타일 */
    .tile-grid {
        display:grid; grid-template-columns:repeat(4,1fr); gap:9px;
        margin-top:12px;
    }
    .tile {
        background:rgba(255,255,255,0.10);
        border:1px solid rgba(255,255,255,0.18);
        border-radius:14px;
        padding:12px 10px 10px 12px;
    }
    .tile-icon { font-size:0.85rem; color:rgba(255,255,255,0.55); margin-bottom:4px; }
    .tile-label { font-size:0.62rem; color:rgba(255,255,255,0.50);
                  letter-spacing:0.08em; text-transform:uppercase; }
    .tile-val { font-size:1.15rem; font-weight:500; color:#FFFFFF; line-height:1.1; margin-top:2px; }
    .tile-sub { font-size:0.68rem; color:rgba(255,255,255,0.50); margin-top:2px; }
    /* 캐스터 브리핑 */
    .caster-box {
        background:rgba(255,255,255,0.10);
        border:1px solid rgba(255,255,255,0.20);
        border-radius:16px;
        padding:16px 18px;
        margin-top:14px;
    }
    .caster-head {
        font-size:0.65rem; font-weight:600; letter-spacing:0.12em;
        color:rgba(255,255,255,0.50); text-transform:uppercase; margin-bottom:8px;
    }
    .caster-headline {
        font-size:1.00rem; font-weight:600; color:#FFFFFF; line-height:1.4; margin-bottom:10px;
    }
    .caster-body {
        font-size:0.82rem; color:rgba(255,255,255,0.78); line-height:1.65;
    }
    .caster-advisory {
        background:rgba(255,160,50,0.25);
        border:1px solid rgba(255,160,50,0.40);
        border-radius:8px;
        padding:7px 12px;
        font-size:0.80rem; color:rgba(255,210,120,0.95);
        margin-top:10px;
    }
    .badge {
        display:inline-block;
        padding:2px 9px; border-radius:20px;
        font-size:0.65rem; font-weight:600; letter-spacing:0.06em;
        margin-left:8px; vertical-align:middle;
    }
    .badge-low  { background:rgba(50,200,100,0.30); color:rgba(100,255,150,0.90); }
    .badge-mid  { background:rgba(255,180,50,0.30);  color:rgba(255,210,120,0.90); }
    .badge-high { background:rgba(255,80,80,0.30);   color:rgba(255,140,140,0.90); }
    .mock-badge {
        background:rgba(255,255,255,0.15); border-radius:6px;
        padding:2px 8px; font-size:0.65rem; color:rgba(255,255,255,0.50);
        float:right; margin-top:-2px;
    }
    </style>
    """, unsafe_allow_html=True)

    # ── 메인 헤더 카드 ────────────────────────────────
    daily0     = daily[0] if daily else {}
    d_max      = daily0.get("temp_max", w.get("temp", 20))
    d_min      = daily0.get("temp_min", w.get("temp", 15) - 5)
    updated    = w.get("updated_at", "--:--")
    mock_label = '<span class="mock-badge">샘플 데이터</span>' if is_mock else ""

    st.markdown(f"""
    <div class="wx-wrap">
      <div class="wx-blur1"></div>
      <div class="wx-blur2"></div>
      {mock_label}
      <div class="wx-city">{w['city']}</div>
      <div class="wx-temp">{w['temp']}°</div>
      <div class="wx-cond">{w['emoji']} {w['condition']}</div>
      <div class="wx-hilow">최고 {d_max}° &nbsp;|&nbsp; 최저 {d_min}°</div>
    </div>
    """, unsafe_allow_html=True)

    # ── 시간별 예보 차트 (Plotly, 다크) ──────────────
    if hourly:
        _render_hourly_chart(hourly[:24])

    # ── 7일 예보 + 데이터 타일 + 캐스터 브리핑 ───────
    col_daily, col_right = st.columns([1, 1], gap="medium")

    with col_daily:
        _render_daily(daily, d_min, d_max)

    with col_right:
        _render_tiles(w)
        _render_caster_box(brief)

    # ── 업데이트 시각 ─────────────────────────────────
    st.markdown(
        f'<div style="text-align:right; font-size:0.68rem; color:#94A3B8; '
        f'margin-top:-8px; margin-bottom:10px;">날씨 업데이트: {updated}</div>',
        unsafe_allow_html=True,
    )


# ── 서브 렌더러 ───────────────────────────────────────

def _render_hourly_chart(hourly: list[dict]) -> None:
    hours = [h["hour"] for h in hourly]
    temps = [h["temp"] for h in hourly]
    prec  = [h["precip_pct"] for h in hourly]

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # 강수확률 막대 (배경)
    fig.add_trace(go.Bar(
        x=hours, y=prec,
        marker_color=_PRECIP_C,
        name="강수확률(%)",
        opacity=0.75,
        hovertemplate="%{x}: 강수 %{y}%<extra></extra>",
    ), secondary_y=True)

    # 기온 라인 (전면)
    fig.add_trace(go.Scatter(
        x=hours, y=temps,
        mode="lines+markers+text",
        line=dict(color="white", width=2.2, shape="spline"),
        marker=dict(size=4, color="white"),
        text=[f"{t}°" if i % 3 == 0 else "" for i, t in enumerate(temps)],
        textposition="top center",
        textfont=dict(size=9, color="white"),
        fill="tozeroy",
        fillcolor="rgba(255,255,255,0.07)",
        name="기온(°C)",
        hovertemplate="%{x}: %{y}°C<extra></extra>",
    ), secondary_y=False)

    # 이모지 어노테이션 (3시간마다)
    for i in range(0, min(len(hourly), 24), 4):
        fig.add_annotation(
            x=hours[i], y=temps[i],
            text=hourly[i]["emoji"],
            showarrow=False,
            yshift=22,
            font=dict(size=13),
            xanchor="center",
        )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=175,
        margin=dict(t=32, b=0, l=8, r=8),
        showlegend=False,
        font=dict(color="white"),
        xaxis=dict(
            tickfont=dict(color=_TEXT_DIM, size=9),
            showgrid=False, zeroline=False, tickangle=0,
        ),
        yaxis=dict(
            tickfont=dict(color="rgba(255,255,255,0.50)", size=9),
            showgrid=True, gridcolor="rgba(255,255,255,0.08)",
            zeroline=False,
        ),
        yaxis2=dict(
            range=[0, 250], showgrid=False, visible=False,
        ),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="rgba(30,60,120,0.9)",
            font_color="white",
            bordercolor="rgba(255,255,255,0.3)",
        ),
    )

    # 차트를 다크 카드 안에 embed
    st.markdown(
        '<div style="background:linear-gradient(175deg,#1a3a6c,#2d6ab0);'
        'border-radius:18px; padding:8px 10px 4px 10px; margin-bottom:14px;'
        'box-shadow:0 4px 20px rgba(0,0,0,0.30);">',
        unsafe_allow_html=True,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown("</div>", unsafe_allow_html=True)


def _render_daily(daily: list[dict], global_min: int, global_max: int) -> None:
    if not daily:
        return

    def _range_pct(mn, mx, gmin, gmax):
        span  = max(gmax - gmin, 1)
        left  = max(0, (mn - gmin) / span * 100)
        width = max(5, (mx - mn) / span * 100)
        return left, width

    g_min = min(d["temp_min"] for d in daily)
    g_max = max(d["temp_max"] for d in daily)
    parts = ['<div class="glass-card"><div class="glass-label">📅 &nbsp;7일 예보</div>']

    for d in daily:
        pp = d.get("precip_pct", 0)
        pp_html = f'<span class="day-precip">💧 {pp}%</span>' if pp >= 20 else '<span class="day-precip"></span>'
        left, width = _range_pct(d["temp_min"], d["temp_max"], g_min, g_max)
        bar = "linear-gradient(90deg,#4aaeff,#ffa500)" if d["temp_max"] >= 25 else "linear-gradient(90deg,#74b9ff,#a8e6cf)"
        bar_html = f'<div class="range-bar-wrap"><div class="range-bar-fill" style="margin-left:{left:.0f}%;width:{width:.0f}%;background:{bar};"></div></div>'
        parts.append(
            f'<div class="day-row">'
            f'<span class="day-label">{d["label"]}</span>'
            f'<span class="day-emoji">{d["emoji"]}</span>'
            f'{pp_html}'
            f'<span class="day-min">{d["temp_min"]}°</span>'
            f'{bar_html}'
            f'<span class="day-max">{d["temp_max"]}°</span>'
            f'</div>'
        )

    parts.append('</div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def _render_tiles(w: dict) -> None:
    # pressure trend 아이콘
    pt = w.get("pressure_trend", "steady")
    pt_arrow = {"rising": "↑", "falling": "↓", "steady": "→"}.get(pt, "→")
    pt_color = {"rising": "rgba(100,255,150,0.9)",
                "falling": "rgba(255,120,120,0.9)",
                "steady": "rgba(255,255,255,0.6)"}.get(pt, "rgba(255,255,255,0.6)")

    tiles = [
        ("💧", "습도",    f"{w.get('humidity',0)}%",      ""),
        ("🌡️", "체감온도", f"{w.get('feels_like',0)}°C",   ""),
        ("🌬️", "풍속",    f"{w.get('wind_speed',0)}km/h", w.get("wind_dir","") + " 방향"),
        ("☁️", "운량",    f"{w.get('cloud_cover',0)}%",   ""),
        ("⬇️", "기압",    f"{w.get('pressure',0)}hPa",
             f'<span style="color:{pt_color}">{pt_arrow} {abs(w.get("pressure_delta3h",0)):.1f}hPa/3h</span>'),
        ("🌊", "이슬점차", f"{w.get('dew_point_spread',0)}°C",
             "낮을수록 포화" if w.get("dew_point_spread", 10) < 5 else ""),
        ("🌧️", "강수(6h)", f"{w.get('next6h_precip_max',0)}%",   "다음 6시간"),
        ("📅", "강수(24h)",f"{w.get('next24h_precip_max',0)}%",  "다음 24시간"),
    ]

    tiles_html = "".join(
        f'<div class="tile">'
        f'<div class="tile-icon">{icon}&nbsp;<span class="tile-label">{label}</span></div>'
        f'<div class="tile-val">{val}</div>'
        f'<div class="tile-sub">{sub}</div>'
        f'</div>'
        for icon, label, val, sub in tiles
    )
    st.markdown(f'<div class="tile-grid">{tiles_html}</div>', unsafe_allow_html=True)


def _render_caster_box(brief: dict) -> None:
    unc    = brief.get("uncertainty", "보통")
    conf   = brief.get("confidence", 70)
    badge_cls = {"낮음": "badge-low", "보통": "badge-mid", "높음": "badge-high"}.get(unc, "badge-mid")

    body_html = "".join(f"<p style='margin:3px 0;'>{s}</p>" for s in brief["body"])
    advisory_html = ""
    if brief.get("advisory"):
        advisory_html = f'<div class="caster-advisory">⚠️ {brief["advisory"]}</div>'

    conf_span = f'<span style="float:right;font-size:0.72rem;color:rgba(255,255,255,0.45);">신뢰도 {conf}%</span>'
    head_html = f'<div class="caster-head">기상캐스터 브리핑 <span class="badge {badge_cls}">불확실성 {unc}</span>{conf_span}</div>'
    st.markdown(
        f'<div class="caster-box">'
        f'{head_html}'
        f'<div class="caster-headline">{brief["headline"]}</div>'
        f'<div class="caster-body">{body_html}</div>'
        f'{advisory_html}'
        f'</div>',
        unsafe_allow_html=True,
    )
