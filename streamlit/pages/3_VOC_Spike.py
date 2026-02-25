"""
VOC Spike — 리뷰 이상 감지 & RDI 모니터링
클린 라이트 테마 | 민트 + 퍼플 액센트
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import random
from data.db_data import load_voc_daily_stats, load_news_articles
from data.sample_data import generate_internal_reviews, generate_platform_summary
from components.review_ticker import render_review_ticker

st.set_page_config(page_title="VOC Spike | Discovery", page_icon="V", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #F8FAFC; }
[data-testid="stSidebar"] { background-color: #FFFFFF; border-right: 1px solid #E2E8F0; }
.block-container { padding: 4.5rem 1.5rem 1rem !important; }
.sec-header {
    border-left: 4px solid #8B5CF6;
    background: #FAF5FF;
    color: #0F172A;
    padding: 6px 14px;
    border-radius: 0 6px 6px 0;
    font-weight: 700; font-size: 0.88rem; margin-bottom: 10px;
}
.spike-card {
    background: #FEF2F2;
    border-left: 4px solid #EF4444;
    border-radius: 8px; padding: 10px 14px; margin: 5px 0;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04);
}
hr { border-color: #E2E8F0 !important; }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300)
def load():
    voc   = load_voc_daily_stats(60)
    nws   = load_news_articles(60)
    revs  = generate_internal_reviews(300, 60)
    psumm = generate_platform_summary()
    return voc, nws, revs, psumm


voc, news, reviews, platform_summary = load()

# ── 긍정 리뷰 티커 ─────────────────────────────────────────
render_review_ticker()

KWS_NEG = ["배송지연", "환불거절", "품질불량", "포장불량", "오배송",
           "취소불가", "고객센터불만", "가품의심", "파손", "늦은답변"]
KWS_POS = ["빠른배송", "친절", "재구매", "만족", "품질우수",
           "적극적해결", "우수포장", "정확한배송", "추천", "가성비"]

random.seed(1234)
voc["neg_kws"] = [json.dumps(random.sample(KWS_NEG, 3), ensure_ascii=False) for _ in range(len(voc))]
voc["pos_kws"] = [json.dumps(random.sample(KWS_POS, 2), ensure_ascii=False) for _ in range(len(voc))]

latest      = voc.iloc[-1]
rdi_now     = latest["rdi_score"]
rdi_prev    = voc.iloc[-8:-1]["rdi_score"].mean()
rdi_delta   = rdi_now - rdi_prev
spike_count = voc["spike_alert"].sum()

# ── 헤더 ───────────────────────────────────────────────────
st.markdown("""
<h1 style="color:#0F172A; font-size:1.5rem; font-weight:800; margin-bottom:4px;">
    VOC Spike — 리뷰 이상 감지 대시보드
</h1>
<p style="color:#64748B; font-size:0.79rem; margin:0 0 14px;">
    K-RDI 모델 (ROC-AUC 0.94) &nbsp;|&nbsp; 7일 예측 &nbsp;|&nbsp; 리뷰 감성 분석
</p>
""", unsafe_allow_html=True)

# ── 긴급 배너 ──────────────────────────────────────────────
if rdi_now > 72:
    st.markdown(f"""
    <div style="background:#FEF2F2; border:1px solid #FECACA; border-radius:8px;
                padding:10px 18px; margin-bottom:14px;">
        <b style="color:#DC2626;">[경고] VOC 스파이크 위험</b>
        &nbsp;— 현재 RDI <b style="color:#DC2626;">{rdi_now:.1f}</b> &nbsp;
        향후 7일 내 스파이크 확률 <b style="color:#DC2626;">82%</b>
    </div>
    """, unsafe_allow_html=True)

# ── KPI ────────────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
for col, label, val, c in [
    (k1, "현재 RDI",      f"{rdi_now:.1f}",
     "#EF4444" if rdi_now > 72 else "#F59E0B" if rdi_now > 50 else "#10B981"),
    (k2, "RDI 변화 (7일)", f"{rdi_delta:+.1f}",
     "#EF4444" if rdi_delta > 5 else "#10B981"),
    (k3, "30일 스파이크",  f"{int(spike_count)}회",  "#8B5CF6"),
    (k4, "평균 VOC율",     f"{(voc['voc_count']/voc['total_reviews']).mean()*100:.1f}%", "#00C4C4"),
]:
    col.markdown(f"""
    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px;
                border-top:4px solid {c}; padding:14px 16px; text-align:center;
                box-shadow:0 1px 3px rgba(0,0,0,0.06);">
        <div style="font-size:1.8rem; font-weight:800; color:{c};">{val}</div>
        <div style="font-size:0.77rem; color:#94A3B8; margin-top:3px;">{label}</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── ROW 2 — RDI 게이지 + 타임라인 ─────────────────────────
cg, ct = st.columns([1, 3])

with cg:
    st.markdown('<div class="sec-header">RDI 게이지</div>', unsafe_allow_html=True)
    rdi_color = "#EF4444" if rdi_now > 72 else "#F59E0B" if rdi_now > 50 else "#10B981"
    fig_rdi_g = go.Figure(go.Indicator(
        mode="gauge+number",
        value=rdi_now,
        number={"font": {"size": 36, "color": rdi_color}, "valueformat": ".1f"},
        gauge={
            "axis": {"range": [0, 100], "tickfont": {"color": "#94A3B8", "size": 10}},
            "bar": {"color": rdi_color, "thickness": 0.25},
            "bgcolor": "rgba(0,0,0,0)",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 30],   "color": "rgba(16,185,129,0.12)"},
                {"range": [30, 50],  "color": "rgba(251,191,36,0.10)"},
                {"range": [50, 72],  "color": "rgba(245,158,11,0.12)"},
                {"range": [72, 100], "color": "rgba(239,68,68,0.12)"},
            ],
            "threshold": {"line": {"color": "#CBD5E1", "width": 2},
                          "thickness": 0.8, "value": 72},
        },
    ))
    fig_rdi_g.add_annotation(
        text="임계값 72",
        x=0.5, y=0.08,
        font={"size": 10, "color": "#94A3B8"},
        showarrow=False,
    )
    fig_rdi_g.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)",
        height=230, margin=dict(t=15, b=5, l=15, r=15),
    )
    st.plotly_chart(fig_rdi_g, width="stretch", config={"displayModeBar": False})

with ct:
    st.markdown('<div class="sec-header">RDI 타임라인 (60일)</div>', unsafe_allow_html=True)

    fig_rdi_tl = make_subplots(specs=[[{"secondary_y": True}]])

    bar_colors = [
        "#EF4444" if r > 72 else "#F59E0B" if r > 50 else "#10B981"
        for r in voc["rdi_score"]
    ]
    fig_rdi_tl.add_trace(go.Bar(
        x=voc["date"], y=voc["rdi_score"],
        marker_color=bar_colors, opacity=0.75, name="RDI",
        hovertemplate="%{x}<br>RDI: %{y:.1f}<extra></extra>",
    ), secondary_y=False)

    fig_rdi_tl.add_trace(go.Scatter(
        x=voc["date"], y=voc["voc_count"],
        mode="lines", line=dict(color="#8B5CF6", width=2), name="VOC 건수",
        hovertemplate="%{x}<br>VOC: %{y}건<extra></extra>",
    ), secondary_y=True)

    fig_rdi_tl.add_hline(y=72, line_dash="dash", line_color="#00C4C4",
                         annotation_text="임계값 72",
                         annotation_font_color="#00C4C4",
                         secondary_y=False)

    spikes = voc[voc["spike_alert"] == 1]
    fig_rdi_tl.add_trace(go.Scatter(
        x=spikes["date"], y=[100] * len(spikes),
        mode="markers",
        marker=dict(symbol="triangle-down", size=9, color="#EF4444"),
        name="Spike Alert",
        hovertemplate="%{x}<br>Spike<extra></extra>",
    ), secondary_y=False)

    fig_rdi_tl.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
        height=230, margin=dict(t=10, b=30, l=40, r=55),
        legend=dict(orientation="h", x=0.5, y=1.08, xanchor="center",
                    font={"size":10,"color":"#475569"}, bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(tickfont={"size":8,"color":"#94A3B8"}, showgrid=False),
        yaxis=dict(range=[0,110], tickfont={"size":8,"color":"#94A3B8"},
                   gridcolor="#E2E8F0",
                   title=dict(text="RDI", font=dict(size=10, color="#94A3B8"))),
        yaxis2=dict(tickfont={"size":8,"color":"#8B5CF6"}, showgrid=False,
                    title=dict(text="VOC 건수", font=dict(size=10, color="#8B5CF6"))),
        barmode="overlay", hovermode="x unified",
    )
    st.plotly_chart(fig_rdi_tl, width="stretch", config={"displayModeBar": False})

# ── ROW 3 — 스파이크 이력 + 키워드 ────────────────────────
cs, ck = st.columns([1.5, 1])

with cs:
    st.markdown('<div class="sec-header">스파이크 감지 이력</div>', unsafe_allow_html=True)
    spike_list = voc[voc["spike_alert"] == 1].sort_values("date", ascending=False).head(10)
    for _, row in spike_list.iterrows():
        rdi   = row["rdi_score"]
        rdi_c = "#EF4444" if rdi > 80 else "#F59E0B"
        neg_kws = json.loads(row.get("neg_kws", "[]"))
        st.markdown(f"""
        <div class="spike-card">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="color:#0F172A; font-weight:700; font-size:0.83rem;">{row['date']}</span>
                <span style="color:{rdi_c}; font-weight:800; font-size:0.85rem;">RDI {rdi:.1f}</span>
            </div>
            <div style="color:#64748B; font-size:0.75rem; margin-top:4px;">
                VOC {row['voc_count']}건 / 총 {row['total_reviews']}건
                ({row['voc_count']/row['total_reviews']*100:.1f}%)
            </div>
            <div style="color:#94A3B8; font-size:0.72rem; margin-top:3px;">
                {', '.join(neg_kws)}
            </div>
        </div>
        """, unsafe_allow_html=True)

with ck:
    st.markdown('<div class="sec-header">부정 키워드 TOP 10</div>', unsafe_allow_html=True)
    kw_counts = {kw: random.randint(20, 200) for kw in KWS_NEG}
    kw_df = pd.DataFrame(list(kw_counts.items()), columns=["keyword", "count"]).sort_values("count", ascending=True)

    fig_kw = go.Figure(go.Bar(
        x=kw_df["count"], y=kw_df["keyword"],
        orientation="h",
        marker_color="#8B5CF6",
        marker_opacity=0.8,
        hovertemplate="%{y}: %{x}건<extra></extra>",
    ))
    fig_kw.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
        height=280, margin=dict(t=5, b=20, l=85, r=20),
        xaxis=dict(tickfont={"size":8,"color":"#94A3B8"}, showgrid=False),
        yaxis=dict(tickfont={"size":9,"color":"#475569"}),
        showlegend=False,
    )
    st.plotly_chart(fig_kw, width="stretch", config={"displayModeBar": False})

# ── ROW 4 — 내부 리뷰 원본 ─────────────────────────────────
st.divider()
st.markdown('<div class="sec-header">내부 리뷰 데이터 (샘플 — 실제 데이터 연결 전 사용)</div>',
            unsafe_allow_html=True)

tab_raw, tab_plat = st.tabs(["리뷰 원본", "플랫폼별 요약"])

with tab_raw:
    fr1, fr2, fr3 = st.columns(3)
    with fr1:
        plat_f = st.selectbox("플랫폼", ["전체"] + list(reviews["platform"].unique()),
                              label_visibility="collapsed")
    with fr2:
        sent_f = st.selectbox("감성", ["전체", "positive", "negative", "neutral"],
                              label_visibility="collapsed", key="rev_sent")
    with fr3:
        cat_f  = st.selectbox("카테고리", ["전체"] + list(reviews["category"].unique()),
                              label_visibility="collapsed", key="rev_cat")

    rv = reviews.copy()
    if plat_f != "전체": rv = rv[rv["platform"] == plat_f]
    if sent_f != "전체": rv = rv[rv["sentiment"] == sent_f]
    if cat_f  != "전체": rv = rv[rv["category"]  == cat_f]

    st.caption(f"조회 건수: {len(rv)}건 / 전체 {len(reviews)}건")

    for _, row in rv.head(20).iterrows():
        nc = {"positive": "#10B981", "negative": "#EF4444", "neutral": "#F59E0B"}.get(
            row["sentiment"], "#94A3B8")
        nc_bg = {"positive": "#F0FDF4", "negative": "#FEF2F2", "neutral": "#FFFBEB"}.get(
            row["sentiment"], "#F8FAFC")
        stars    = "★" * int(row["rating"]) + "☆" * (5 - int(row["rating"]))
        voc_badge = (
            '<span style="background:#FEE2E2; color:#DC2626; padding:1px 7px; '
            'border-radius:10px; font-size:0.67rem; font-weight:700; margin-left:6px;">VOC</span>'
            if row["is_voc"] else ""
        )
        st.markdown(f"""
        <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-left:3px solid {nc};
                    border-radius:8px; padding:11px 14px; margin:4px 0;
                    box-shadow:0 1px 2px rgba(0,0,0,0.04);">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="color:#94A3B8; font-size:0.71rem;">
                    {row['review_date']} &nbsp;·&nbsp; {row['platform']} &nbsp;·&nbsp; {row['category']}
                </span>
                <span>
                    <span style="color:#F59E0B; font-size:0.82rem; letter-spacing:-1px;">{stars}</span>
                    {voc_badge}
                </span>
            </div>
            <div style="color:#0F172A; font-size:0.84rem; margin-top:6px; line-height:1.6;">
                {row['review_text']}
            </div>
        </div>
        """, unsafe_allow_html=True)

with tab_plat:
    st.markdown('<div class="sec-header" style="margin-top:4px;">플랫폼별 VOC 현황</div>',
                unsafe_allow_html=True)

    fig_plat = go.Figure(go.Bar(
        x=platform_summary["platform"],
        y=platform_summary["voc_rate"],
        marker_color=[
            "#EF4444" if v > 15 else "#F59E0B" if v > 10 else "#00C4C4"
            for v in platform_summary["voc_rate"]
        ],
        text=[f"{v:.1f}%" for v in platform_summary["voc_rate"]],
        textposition="outside",
        textfont={"color": "#475569", "size": 10},
        hovertemplate="%{x}<br>VOC율: %{y:.1f}%<extra></extra>",
    ))
    fig_plat.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
        height=230, margin=dict(t=10, b=40, l=40, r=10),
        xaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, showgrid=False),
        yaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, gridcolor="#E2E8F0"),
        showlegend=False,
    )
    st.plotly_chart(fig_plat, width="stretch", config={"displayModeBar": False})

    disp = platform_summary.copy()
    disp.columns = ["플랫폼", "총 리뷰", "VOC 건수", "VOC율 (%)", "평균 평점"]

    def _color_voc(val):
        if val >= 18:
            return "background-color: #FEE2E2; color: #DC2626"
        elif val >= 12:
            return "background-color: #FEF3C7; color: #D97706"
        return "background-color: #DCFCE7; color: #16A34A"

    st.dataframe(
        disp.style.map(_color_voc, subset=["VOC율 (%)"]),
        width="stretch", hide_index=True,
    )

# ── ROW 5 — 스파이크 날짜 뉴스 ────────────────────────────
st.divider()
st.markdown('<div class="sec-header">스파이크 일자 관련 뉴스 조회</div>', unsafe_allow_html=True)

spike_dates = sorted(voc[voc["spike_alert"] == 1]["date"].tolist(), reverse=True)
if spike_dates:
    sel_date = st.selectbox("스파이크 날짜", spike_dates, label_visibility="collapsed")
    try:
        sel_dt = datetime.strptime(sel_date, "%Y-%m-%d")
        nearby = news[news["published_at"].str[:10].apply(
            lambda d: abs((datetime.strptime(d, "%Y-%m-%d") - sel_dt).days) <= 3
        )]
    except Exception:
        nearby = pd.DataFrame()

    if nearby.empty:
        st.caption("해당 날짜 주변 뉴스가 없습니다.")
    else:
        for _, row in nearby.head(8).iterrows():
            nc  = {"positive": "#10B981", "negative": "#EF4444", "neutral": "#F59E0B"}.get(
                row["sentiment"], "#94A3B8")
            kws = ", ".join(row["keywords"]) if isinstance(row["keywords"], list) else row["keywords"]
            st.markdown(f"""
            <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-left:3px solid {nc};
                        border-radius:8px; padding:10px 14px; margin:5px 0;
                        box-shadow:0 1px 2px rgba(0,0,0,0.04);">
                <div style="font-weight:700; color:#0F172A; font-size:0.84rem;">{row['title']}</div>
                <div style="font-size:0.72rem; color:#64748B; margin-top:4px;">
                    {row['source']} &nbsp;|&nbsp; {row['published_at']}
                    &nbsp;|&nbsp; Impact <b style="color:#8B5CF6;">{row['impact_score']}</b>
                    &nbsp;|&nbsp; <b style="color:{nc};">{row['sentiment']}</b>
                </div>
                <div style="font-size:0.69rem; color:#94A3B8; margin-top:3px;">{kws}</div>
            </div>
            """, unsafe_allow_html=True)

# ── 모델 성능 ──────────────────────────────────────────────
st.divider()
st.markdown('<div class="sec-header">K-RDI 모델 성능 (k_rdi_backtest)</div>', unsafe_allow_html=True)
m1, m2, m3, m4, m5 = st.columns(5)
for col, label, val, c in [
    (m1, "ROC-AUC",               "0.94", "#10B981"),
    (m2, "Precision",             "0.50", "#00C4C4"),
    (m3, "Recall",                "0.86", "#8B5CF6"),
    (m4, "Hit Rate (Top 10%)",    "82%",  "#F59E0B"),
    (m5, "Baseline",              "15%",  "#94A3B8"),
]:
    col.markdown(f"""
    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:8px;
                border-top:3px solid {c}; padding:12px; text-align:center;
                box-shadow:0 1px 2px rgba(0,0,0,0.04);">
        <div style="font-size:1.5rem; font-weight:800; color:{c};">{val}</div>
        <div style="font-size:0.7rem; color:#94A3B8; margin-top:3px;">{label}</div>
    </div>
    """, unsafe_allow_html=True)
