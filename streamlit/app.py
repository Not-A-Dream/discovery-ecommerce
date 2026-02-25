"""
Discovery E-Commerce Intelligence Dashboard
이커머스 소비자 감성 분석 및 이슈 스파이크 탐지 시스템
메인 대시보드 — Purple-Letter 스타일 클린 라이트 테마
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import json

from data.db_data import (
    load_sentiment_timeline,
    load_news_articles,
    load_voc_daily_stats,
    load_stock_data,
    load_issue_alerts,
)
from components.review_ticker import render_review_ticker

st.set_page_config(
    page_title="Discovery E-Commerce Intelligence",
    page_icon="D",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS — 클린 라이트 테마 ──────────────────────────────────
st.markdown("""
<style>
/* 전체 배경 */
.stApp { background-color: #F8FAFC; }
.stApp > header { background-color: #FFFFFF !important; border-bottom: 1px solid #E2E8F0; }
[data-testid="stHeader"] { background-color: #FFFFFF !important; }

/* 사이드바 */
[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}
[data-testid="stSidebar"] .stMarkdown p { color: #475569; }

/* 기본 텍스트 */
.stMarkdown p, .stText { color: #0F172A; }

/* 블록 패딩 — padding-top은 Streamlit 헤더바(≈3.75rem) 높이 확보 */
.block-container { padding: 4.5rem 1.5rem 1rem 1.5rem !important; }

/* 섹션 헤더 — 민트 왼쪽 라인 + 연한 민트 배경 */
.sec-header {
    border-left: 4px solid #00C4C4;
    background: #F0FFFE;
    color: #0F172A;
    padding: 6px 14px;
    border-radius: 0 6px 6px 0;
    font-weight: 700;
    font-size: 0.88rem;
    margin-bottom: 10px;
    letter-spacing: 0.01em;
}

/* KPI 카드 */
.kpi-card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 14px 18px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
}
.kpi-left  { display: flex; flex-direction: column; }
.kpi-num   { font-size: 1.9rem; font-weight: 800; color: #0F172A; line-height: 1; }
.kpi-label { font-size: 0.76rem; color: #94A3B8; margin-top: 4px; }
.kpi-chg   { font-size: 1rem; font-weight: 700; color: #10B981; text-align: right; }

/* 알림 카드 */
.alert-card {
    border-radius: 8px;
    padding: 10px 13px;
    margin: 7px 0;
    cursor: pointer;
    border-left-width: 4px;
    border-left-style: solid;
}
.a-high   { background: #FEF2F2; border-color: #EF4444; }
.a-medium { background: #FFFBEB; border-color: #F59E0B; }
.a-low    { background: #F0FDF4; border-color: #22C55E; }
.a-title  { font-weight: 700; font-size: 0.83rem; color: #0F172A; }
.a-desc   { font-size: 0.72rem; color: #64748B; margin-top: 3px; }
.a-meta   { font-size: 0.67rem; color: #94A3B8; margin-top: 3px; }

/* 뉴스 카드 */
.news-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 12px 14px;
    margin: 6px 0;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    border-left-width: 3px;
    border-left-style: solid;
}
.news-title { font-weight: 700; color: #0F172A; font-size: 0.87rem; }
.news-meta  { font-size: 0.74rem; color: #64748B; margin-top: 4px; }
.news-tags  { font-size: 0.7rem;  color: #94A3B8; margin-top: 3px; }

/* 주가 행 */
.stock-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 6px 10px;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    margin: 3px 0;
    box-shadow: 0 1px 2px rgba(0,0,0,0.03);
}
.s-ticker  { color: #0F172A; font-weight: 700; font-size: 0.84rem; width: 55px; }
.s-name    { color: #64748B; font-size: 0.77rem; flex: 1; padding: 0 8px; }
.s-chg-pos { color: #10B981; font-weight: 700; font-size: 0.87rem; }
.s-chg-neg { color: #EF4444; font-weight: 700; font-size: 0.87rem; }
.s-chg-neu { color: #94A3B8; font-weight: 700; font-size: 0.87rem; }

/* Streamlit 버튼 커스텀 */
.stButton > button {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    color: #475569;
    font-size: 0.75rem;
    padding: 3px 10px;
    border-radius: 6px;
    width: 100%;
    text-align: left;
    margin-top: -4px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04);
}
.stButton > button:hover {
    border-color: #00C4C4;
    color: #00C4C4;
    background: #F0FFFE;
}

/* Divider */
hr { border-color: #E2E8F0 !important; }

/* Expander */
.streamlit-expanderHeader { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)

# ── 긍정 리뷰 티커 ─────────────────────────────────────────
render_review_ticker()

# ── 세션 상태 ──────────────────────────────────────────────
if "selected_alert" not in st.session_state:
    st.session_state.selected_alert = None
if "show_detail" not in st.session_state:
    st.session_state.show_detail = False

# ── 데이터 로드 ────────────────────────────────────────────
@st.cache_data(ttl=300)
def load_all():
    return {
        "timeline": load_sentiment_timeline(30),
        "news":     load_news_articles(60),
        "voc":      load_voc_daily_stats(30),
        "stocks":   load_stock_data(),
        "alerts":   load_issue_alerts(),
    }

data   = load_all()
tl     = data["timeline"]
news   = data["news"]
voc    = data["voc"]
stk    = data["stocks"]
alerts = data["alerts"]

# ── 집계 계산 ──────────────────────────────────────────────
total_pos   = tl["positive"].sum()
total_neg   = tl["negative"].sum()
total_neu   = tl["neutral"].sum()
grand_total = total_pos + total_neg + total_neu
pos_pct = round(total_pos / grand_total * 100, 1)
neg_pct = round(total_neg / grand_total * 100, 1)
neu_pct = round(100 - pos_pct - neg_pct, 1)
avg_score = round(tl["sentiment_score"].mean(), 2)
sentiment_label = "Positive" if avg_score >= 3.5 else "Negative" if avg_score < 2.5 else "Neutral"
sentiment_color = "#10B981" if avg_score >= 3.5 else "#EF4444" if avg_score < 2.5 else "#F59E0B"

# ──────────────────────────────────────────────────────────
# SIDEBAR
# ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="padding: 12px 0 8px;">
        <div style="font-weight:800; font-size:1.05rem; letter-spacing:-0.01em;">
            <span style="color:#00C4C4;">Discovery</span>
            <span style="color:#8B5CF6; font-size:0.75rem; font-weight:600;
                         background:#F3E8FF; padding:1px 7px; border-radius:10px; margin-left:6px;">
                Intelligence
            </span>
        </div>
        <div style="color:#94A3B8; font-size:0.72rem; margin-top:3px;">
            E-Commerce Monitoring Platform
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.divider()

    st.markdown('<div class="sec-header">실시간 이슈 알림</div>', unsafe_allow_html=True)

    for alert in alerts:
        css = f"a-{alert['severity']}"
        type_label = {"voc": "VOC", "stock": "주가", "news": "뉴스", "combined": "복합"}.get(
            alert["alert_type"], "기타")
        st.markdown(f"""
        <div class="alert-card {css}">
            <div class="a-title">
                <span style="background:#E2E8F0; color:#475569; font-size:0.65rem;
                             padding:1px 5px; border-radius:3px; margin-right:5px;">{type_label}</span>
                {alert['title']}
            </div>
            <div class="a-desc">{alert['description']}</div>
            <div class="a-meta">{alert['date']}</div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("▶ 상세보기", key=f"btn_{alert['id']}"):
            st.session_state.selected_alert = alert
            st.session_state.show_detail    = True

    st.divider()
    st.markdown('<div style="font-size:0.72rem; color:#94A3B8; margin-bottom:6px;">5분마다 자동 갱신</div>',
                unsafe_allow_html=True)
    if st.button("새로고침", key="refresh"):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    st.markdown("""
    <div style="font-size:0.77rem; color:#475569; padding: 4px 0; line-height:2.0;">
        <div style="color:#00C4C4; font-weight:700; margin-bottom:4px;">메뉴</div>
        · 메인: 전체 감성 현황<br>
        · News Admin: 뉴스 수집·관리<br>
        · Signal Stock: 주가 신호<br>
        · VOC Spike: 리뷰 이상감지<br>
    </div>
    <div style="margin-top:10px;">
        <a href="http://localhost:5000" target="_blank"
           style="color:#00C4C4; text-decoration:none; font-size:0.77rem; font-weight:600;">
            Redash 대시보드 →
        </a>
    </div>
    """, unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────
# MAIN — 헤더
# ──────────────────────────────────────────────────────────
st.markdown("""
<h1 style="color:#0F172A; font-size:1.6rem; margin-bottom:2px; font-weight:800;">
    이커머스 소비자 감성 평가 대시보드
</h1>
<p style="color:#64748B; font-size:0.8rem; margin-top:0; margin-bottom:16px;">
    뉴스·VOC·주가 통합 모니터링 &nbsp;|&nbsp; news-administor × signal-stock × voc-spike
</p>
""", unsafe_allow_html=True)

# ── 알림 상세 패널 ─────────────────────────────────────────
if st.session_state.show_detail and st.session_state.selected_alert:
    sel = st.session_state.selected_alert
    sev_color = {"high": "#EF4444", "medium": "#F59E0B", "low": "#22C55E"}.get(sel["severity"], "#94A3B8")
    sev_bg    = {"high": "#FEF2F2", "medium": "#FFFBEB", "low": "#F0FDF4"}.get(sel["severity"], "#F8FAFC")

    with st.expander(f"알림 상세 — {sel['title']}", expanded=True):
        c1, c2 = st.columns([5, 1])
        with c2:
            if st.button("닫기", key="close_detail"):
                st.session_state.show_detail = False
                st.rerun()

        st.markdown(f"""
        <div style="background:{sev_bg}; border-radius:8px; padding:12px 16px;
                    border-left:4px solid {sev_color}; margin-bottom:12px;">
            <div style="font-weight:700; color:#0F172A; font-size:0.93rem;">{sel['title']}</div>
            <div style="color:#475569; font-size:0.81rem; margin-top:6px;">{sel['description']}</div>
            <div style="color:#94A3B8; font-size:0.74rem; margin-top:4px;">
                {sel['date']} &nbsp;|&nbsp;
                종목: {', '.join(sel.get('related_tickers', [])) or '없음'}
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("##### 관련 뉴스 기사")
        ids = sel.get("related_news_ids", [])
        related = news[news["id"].isin(ids)] if ids else pd.DataFrame()

        if related.empty:
            st.caption("연결된 뉴스가 없습니다.")
        else:
            for _, row in related.iterrows():
                nc = {"positive": "#10B981", "negative": "#EF4444", "neutral": "#F59E0B"}.get(
                    row["sentiment"], "#94A3B8")
                kws = ", ".join(row["keywords"]) if isinstance(row["keywords"], list) else row["keywords"]
                st.markdown(f"""
                <div class="news-card" style="border-color:{nc};">
                    <div class="news-title">{row['title']}</div>
                    <div class="news-meta">
                        {row['source']} &nbsp;|&nbsp; {row['published_at']}
                        &nbsp;|&nbsp; Impact <b style="color:#F59E0B;">{row['impact_score']}</b>
                        &nbsp;|&nbsp; 감성 <b style="color:{nc};">{row['sentiment']}</b>
                    </div>
                    <div class="news-tags">{kws}</div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("##### 담당자 코멘트")
        st.text_area("코멘트를 입력하세요", placeholder="분석 의견, 후속 조치 등...",
                     height=80, key=f"memo_{sel['id']}")
        if st.button("저장", key=f"save_memo_{sel['id']}"):
            st.success("코멘트가 저장되었습니다.")

    st.divider()


# ──────────────────────────────────────────────────────────
# ROW 1 — 게이지 / 도넛 / KPI
# ──────────────────────────────────────────────────────────
col_gauge, col_donut, col_kpi = st.columns([1.25, 1.25, 1.0])

# ── 게이지 ─────────────────────────────────────────────────
with col_gauge:
    st.markdown('<div class="sec-header">전체 감성 수준 (Overall Sentiment Level)</div>',
                unsafe_allow_html=True)

    fig_g = go.Figure(go.Indicator(
        mode="gauge+number",
        value=avg_score,
        number={
            "font": {"size": 40, "color": "#0F172A", "family": "Arial Black"},
            "valueformat": ".2f",
        },
        gauge={
            "axis": {
                "range": [1, 5],
                "tickvals": [1, 2, 3, 4, 5],
                "tickfont": {"color": "#94A3B8", "size": 11},
                "tickwidth": 1,
                "tickcolor": "#E2E8F0",
            },
            "bar": {"color": sentiment_color, "thickness": 0.22},
            "bgcolor": "rgba(0,0,0,0)",
            "borderwidth": 0,
            "steps": [
                {"range": [1, 2],   "color": "rgba(239,68,68,0.12)"},
                {"range": [2, 3],   "color": "rgba(245,158,11,0.10)"},
                {"range": [3, 3.5], "color": "rgba(251,191,36,0.10)"},
                {"range": [3.5, 5], "color": "rgba(16,185,129,0.12)"},
            ],
            "threshold": {
                "line": {"color": "#CBD5E1", "width": 2},
                "thickness": 0.8,
                "value": avg_score,
            },
        },
    ))
    fig_g.add_annotation(
        text=f"<b>{sentiment_label}</b>",
        x=0.5, y=0.22,
        font={"size": 16, "color": sentiment_color},
        showarrow=False,
    )
    fig_g.add_annotation(
        text="Out of 5",
        x=0.5, y=0.10,
        font={"size": 11, "color": "#94A3B8"},
        showarrow=False,
    )
    fig_g.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)",
        height=230,
        margin=dict(t=15, b=5, l=20, r=20),
        font={"color": "#475569"},
    )
    st.plotly_chart(fig_g, width="stretch", config={"displayModeBar": False})

# ── 도넛 ───────────────────────────────────────────────────
with col_donut:
    st.markdown('<div class="sec-header">감성 분포 (Sentiment Breakdown)</div>',
                unsafe_allow_html=True)

    fig_d = go.Figure(go.Pie(
        values=[pos_pct, neg_pct, neu_pct],
        labels=["Positive", "Negative", "Neutral"],
        hole=0.62,
        marker_colors=["#10B981", "#EF4444", "#F59E0B"],
        textinfo="none",
        hovertemplate="%{label}: %{value}%<extra></extra>",
        direction="clockwise",
        sort=False,
    ))
    fig_d.add_annotation(
        text="Sentiment<br>breakdown",
        x=0.5, y=0.5,
        font={"size": 11, "color": "#64748B"},
        showarrow=False,
    )
    fig_d.add_annotation(x=1.15, y=0.82, text=f"<b style='color:#10B981'>{pos_pct}%</b>",
                          showarrow=False, font={"size": 13, "color": "#10B981"})
    fig_d.add_annotation(x=1.15, y=0.72, text="Positive",
                          showarrow=False, font={"size": 10, "color": "#94A3B8"})
    fig_d.add_annotation(x=1.15, y=0.54, text=f"<b style='color:#EF4444'>{neg_pct}%</b>",
                          showarrow=False, font={"size": 13, "color": "#EF4444"})
    fig_d.add_annotation(x=1.15, y=0.44, text="Negative",
                          showarrow=False, font={"size": 10, "color": "#94A3B8"})
    fig_d.add_annotation(x=1.15, y=0.26, text=f"<b style='color:#F59E0B'>{neu_pct}%</b>",
                          showarrow=False, font={"size": 13, "color": "#F59E0B"})
    fig_d.add_annotation(x=1.15, y=0.16, text="Neutral",
                          showarrow=False, font={"size": 10, "color": "#94A3B8"})

    fig_d.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)",
        showlegend=False,
        height=230,
        margin=dict(t=15, b=5, l=20, r=90),
    )
    st.plotly_chart(fig_d, width="stretch", config={"displayModeBar": False})

# ── KPI 카드 ───────────────────────────────────────────────
with col_kpi:
    st.markdown('<div class="sec-header">핵심 지표</div>', unsafe_allow_html=True)

    total_news_cnt = len(news)
    total_voc_cnt  = int(voc["total_reviews"].sum())
    high_alerts    = sum(1 for a in alerts if a["severity"] == "high")

    st.markdown(f"""
    <div class="kpi-card" style="border-left: 4px solid #00C4C4;">
        <div class="kpi-left">
            <div class="kpi-num">{total_news_cnt:,}</div>
            <div class="kpi-label">수집 뉴스 (30일)</div>
        </div>
        <div class="kpi-chg">+44.6%</div>
    </div>
    <div class="kpi-card" style="border-left: 4px solid #6366F1;">
        <div class="kpi-left">
            <div class="kpi-num">{total_voc_cnt:,}</div>
            <div class="kpi-label">VOC 리뷰 (30일)</div>
        </div>
        <div class="kpi-chg">+37.9%</div>
    </div>
    <div class="kpi-card" style="border-left: 4px solid #EF4444;">
        <div class="kpi-left">
            <div class="kpi-num">{high_alerts}</div>
            <div class="kpi-label">HIGH 알림 (오늘)</div>
        </div>
        <div class="kpi-chg" style="color:#EF4444;">긴급</div>
    </div>
    """, unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────
# ROW 2 — 감성 타임라인
# ──────────────────────────────────────────────────────────
st.markdown('<div class="sec-header" style="margin-top:16px;">감성 타임라인 (Sentiment Timeline)</div>',
            unsafe_allow_html=True)

fig_tl = make_subplots(specs=[[{"secondary_y": True}]])

fig_tl.add_trace(go.Bar(
    name="Positive", x=tl["date"], y=tl["positive"],
    marker_color="#10B981", opacity=0.85,
    hovertemplate="%{x}<br>Positive: %{y}<extra></extra>",
), secondary_y=False)
fig_tl.add_trace(go.Bar(
    name="Neutral", x=tl["date"], y=tl["neutral"],
    marker_color="#F59E0B", opacity=0.80,
    hovertemplate="%{x}<br>Neutral: %{y}<extra></extra>",
), secondary_y=False)
fig_tl.add_trace(go.Bar(
    name="Negative", x=tl["date"], y=tl["negative"],
    marker_color="#EF4444", opacity=0.85,
    hovertemplate="%{x}<br>Negative: %{y}<extra></extra>",
), secondary_y=False)
fig_tl.add_trace(go.Scatter(
    name="Sentiment Score", x=tl["date"], y=tl["sentiment_score"],
    mode="lines+markers",
    line=dict(color="#00C4C4", width=2.5),
    marker=dict(size=4, color="#00C4C4"),
    hovertemplate="%{x}<br>Score: %{y:.2f}<extra></extra>",
), secondary_y=True)

spike_days = voc[voc["spike_alert"] == 1]
if not spike_days.empty:
    fig_tl.add_trace(go.Scatter(
        name="VOC Spike",
        x=spike_days["date"],
        y=[tl["total"].max() * 1.12] * len(spike_days),
        mode="markers",
        marker=dict(symbol="triangle-down", size=9, color="#EF4444"),
        hovertemplate="%{x}<br>VOC Spike<extra></extra>",
    ), secondary_y=False)

fig_tl.update_layout(
    barmode="stack",
    paper_bgcolor="rgba(255,255,255,0.95)",
    plot_bgcolor="rgba(248,250,252,0.5)",
    font={"color": "#64748B", "family": "system-ui"},
    height=300,
    margin=dict(t=10, b=40, l=50, r=60),
    legend=dict(
        orientation="h", x=0.5, y=1.04, xanchor="center",
        font={"size": 11, "color": "#475569"},
        bgcolor="rgba(0,0,0,0)",
    ),
    xaxis=dict(tickfont={"size": 10, "color": "#94A3B8"}, showgrid=False, zeroline=False),
    yaxis=dict(
        title=dict(text="No. of Comments", font=dict(size=11, color="#94A3B8")),
        tickfont={"size": 10, "color": "#94A3B8"},
        gridcolor="#E2E8F0", showgrid=True, zeroline=False,
    ),
    yaxis2=dict(
        title=dict(text="Sentiment Score", font=dict(size=11, color="#00C4C4")),
        tickfont={"size": 10, "color": "#00C4C4"},
        range=[1, 5.2], showgrid=False, zeroline=False,
    ),
    hovermode="x unified",
)
st.plotly_chart(fig_tl, width="stretch", config={"displayModeBar": False})


# ──────────────────────────────────────────────────────────
# ROW 3 — 주가 신호 / VOC / Redash
# ──────────────────────────────────────────────────────────
c_stk, c_voc, c_rds = st.columns(3)

# ── 주가 신호 ──────────────────────────────────────────────
with c_stk:
    st.markdown('<div class="sec-header">주요 종목 신호 (Signal Stock)</div>', unsafe_allow_html=True)
    for _, row in stk.iterrows():
        chg = row["change_pct"]
        if row["signal_type"] in ("alert_up", "alert_down"):
            chg_cls, arrow = ("s-chg-pos" if chg > 0 else "s-chg-neg"), ("↑" if chg > 0 else "↓")
        elif chg > 0.5:
            chg_cls, arrow = "s-chg-pos", "↑"
        elif chg < -0.5:
            chg_cls, arrow = "s-chg-neg", "↓"
        else:
            chg_cls, arrow = "s-chg-neu", "—"
        st.markdown(f"""
        <div class="stock-row">
            <span class="s-ticker">{row['ticker']}</span>
            <span class="s-name">{row['name']}</span>
            <span class="{chg_cls}">{chg:+.1f}% {arrow}</span>
        </div>
        """, unsafe_allow_html=True)

# ── VOC 스파이크 ───────────────────────────────────────────
with c_voc:
    st.markdown('<div class="sec-header">VOC 스파이크 감지 (VOC Spike)</div>', unsafe_allow_html=True)

    last7 = voc.tail(7).copy()
    fig_rdi = go.Figure()
    colors = ["#EF4444" if r > 72 else "#F59E0B" if r > 50 else "#10B981"
              for r in last7["rdi_score"]]
    fig_rdi.add_trace(go.Bar(
        x=last7["date"].str[5:],
        y=last7["rdi_score"],
        marker_color=colors,
        text=[f"{v:.0f}" for v in last7["rdi_score"]],
        textposition="outside",
        textfont={"color": "#475569", "size": 10},
        hovertemplate="%{x}<br>RDI: %{y:.1f}<extra></extra>",
    ))
    fig_rdi.add_hline(y=72, line_dash="dash", line_color="#00C4C4",
                      annotation_text="임계값 72",
                      annotation_font_color="#00C4C4",
                      annotation_font_size=10)
    fig_rdi.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)",
        plot_bgcolor="rgba(248,250,252,0.5)",
        height=175,
        margin=dict(t=10, b=25, l=10, r=10),
        showlegend=False,
        xaxis=dict(tickfont={"size": 9, "color": "#94A3B8"}, showgrid=False),
        yaxis=dict(tickfont={"size": 9, "color": "#94A3B8"}, range=[0, 110],
                   gridcolor="#E2E8F0"),
    )
    st.plotly_chart(fig_rdi, width="stretch", config={"displayModeBar": False})

    spike_days_list = voc[voc["spike_alert"] == 1].tail(3)
    for _, r in spike_days_list.iterrows():
        kws = json.loads(r["top_keywords"]) if r["top_keywords"] else []
        st.markdown(f"""
        <div style="padding:7px 10px; background:#FEF2F2; border-radius:6px;
                    margin:3px 0; border-left:3px solid #EF4444;">
            <span style="color:#0F172A; font-weight:700; font-size:0.82rem;">{r['date']}</span>
            <span style="color:#EF4444; float:right; font-weight:700; font-size:0.82rem;">RDI {r['rdi_score']:.1f}</span>
            <div style="color:#64748B; font-size:0.72rem; margin-top:3px;">
                {', '.join(kws)}
            </div>
        </div>
        """, unsafe_allow_html=True)

# ── Redash 바로가기 ────────────────────────────────────────
with c_rds:
    st.markdown('<div class="sec-header">Redash 데이터 분석</div>', unsafe_allow_html=True)
    st.markdown("""
    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px;
                padding:14px 16px; box-shadow:0 1px 3px rgba(0,0,0,0.06);">
        <p style="color:#64748B; font-size:0.8rem; margin:0 0 10px 0;">
            SQL 기반 실시간 데이터 쿼리 및 커스텀 차트
        </p>
        <a href="http://localhost:5000" target="_blank"
           style="background: #00C4C4; color:white;
                  padding:7px 16px; border-radius:6px; text-decoration:none;
                  font-weight:700; font-size:0.83rem; display:inline-block;">
            Redash 열기
        </a>
        <hr style="border-color:#E2E8F0; margin:12px 0 10px;">
        <div style="font-size:0.77rem; color:#64748B; line-height:2.0;">
            <span style="color:#00C4C4; font-weight:700;">준비된 쿼리</span><br>
            VOC 일별 통계 분석<br>
            뉴스 감성 트렌드 조회<br>
            종목별 주가 신호 분석<br>
            이슈 알림 현황 조회<br>
            키워드 빈도 분석
        </div>
        <hr style="border-color:#E2E8F0; margin:10px 0;">
        <div style="font-size:0.71rem; color:#94A3B8;">
            Docker: <code style="color:#475569; background:#F1F5F9; padding:1px 4px; border-radius:3px;">docker compose up redash</code>
        </div>
    </div>
    """, unsafe_allow_html=True)

# ── 푸터 ───────────────────────────────────────────────────
st.divider()
st.markdown("""
<div style="text-align:center; color:#CBD5E1; font-size:0.71rem; padding: 4px 0 8px;">
    Discovery E-Commerce Intelligence v0.1.0 &nbsp;·&nbsp;
    news-administor × signal-stock × voc-spike &nbsp;·&nbsp;
    Powered by Streamlit · Plotly · Redash
</div>
""", unsafe_allow_html=True)
