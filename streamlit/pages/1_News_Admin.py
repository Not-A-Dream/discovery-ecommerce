"""
News Admin — 뉴스 수집·스코어링·메모 관리
Purple-Letter 클린 라이트 테마
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from data.db_data import load_news_articles, load_sentiment_timeline
from components.review_ticker import render_review_ticker

st.set_page_config(page_title="News Admin | Discovery", page_icon="N", layout="wide")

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
.news-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px; padding: 13px 15px;
    margin: 7px 0;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    border-left: 3px solid #E2E8F0;
    transition: box-shadow 0.15s;
}
.news-card:hover {
    box-shadow: 0 3px 8px rgba(139,92,246,0.12);
    border-left-color: #8B5CF6;
}
.nc-title  { font-weight: 700; color: #0F172A; font-size: 0.87rem; }
.nc-meta   { font-size: 0.74rem; color: #64748B; margin-top: 4px; }
.nc-score  { font-size: 0.77rem; margin-top: 3px; }
.nc-tags   { font-size: 0.7rem;  color: #94A3B8; margin-top: 3px; }
.impact-badge {
    display:inline-block; padding: 2px 8px; border-radius: 12px;
    font-size: 0.71rem; font-weight: 700; margin-right: 5px;
}
.stTextInput input, .stTextArea textarea {
    background-color: #FFFFFF !important; color: #0F172A !important;
    border: 1px solid #E2E8F0 !important; border-radius: 6px !important;
}
hr { border-color: #E2E8F0 !important; }
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=300)
def load():
    return load_news_articles(80), load_sentiment_timeline(30)

news_df, tl = load()

# ── 긍정 리뷰 티커 ─────────────────────────────────────────
render_review_ticker()

# ── 헤더 ───────────────────────────────────────────────────
st.markdown("""
<h1 style="color:#0F172A; font-size:1.5rem; font-weight:800; margin-bottom:4px;">
    News Admin — 뉴스 수집·관리 허브
</h1>
<p style="color:#64748B; font-size:0.79rem; margin:0 0 14px;">
    Purple-Letter ImpactScore 엔진 &nbsp;|&nbsp; RSS/API 자동 수집 &nbsp;|&nbsp; Human-in-the-Loop 큐레이션
</p>
""", unsafe_allow_html=True)

# ── KPI 카드 ───────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
total = len(news_df)
pos_n = (news_df["sentiment"] == "positive").sum()
neg_n = (news_df["sentiment"] == "negative").sum()

for col, label, val, color in [
    (k1, "총 수집 뉴스",  f"{total}건",  "#00C4C4"),
    (k2, "긍정 기사",     f"{pos_n}건",  "#10B981"),
    (k3, "부정 기사",     f"{neg_n}건",  "#EF4444"),
    (k4, "평균 Impact",   f"{news_df['impact_score'].mean():.1f}", "#8B5CF6"),
]:
    col.markdown(f"""
    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px;
                border-top:4px solid {color}; padding:14px 16px; text-align:center;
                box-shadow:0 1px 3px rgba(0,0,0,0.06);">
        <div style="font-size:1.6rem; font-weight:800; color:{color};">{val}</div>
        <div style="font-size:0.77rem; color:#94A3B8; margin-top:4px;">{label}</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── 차트 ───────────────────────────────────────────────────
ca, cb = st.columns(2)

with ca:
    st.markdown('<div class="sec-header">감성 점수 트렌드 (30일)</div>', unsafe_allow_html=True)
    fig_line = go.Figure()
    fig_line.add_trace(go.Scatter(
        x=tl["date"], y=tl["sentiment_score"],
        mode="lines+markers",
        line=dict(color="#8B5CF6", width=2.5),
        marker=dict(size=4, color="#8B5CF6"),
        fill="tozeroy",
        fillcolor="rgba(139,92,246,0.08)",
        name="Sentiment Score",
    ))
    fig_line.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
        height=200, margin=dict(t=5, b=30, l=40, r=10),
        xaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, showgrid=False),
        yaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, range=[1,5.2],
                   gridcolor="#E2E8F0"),
        showlegend=False,
    )
    st.plotly_chart(fig_line, width="stretch", config={"displayModeBar": False})

with cb:
    st.markdown('<div class="sec-header">ImpactScore 분포</div>', unsafe_allow_html=True)
    fig_hist = px.histogram(
        news_df, x="impact_score", nbins=16,
        color_discrete_sequence=["#00C4C4"],
    )
    fig_hist.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
        height=200, margin=dict(t=5, b=30, l=40, r=10),
        xaxis=dict(title="", tickfont={"size":9,"color":"#94A3B8"}, showgrid=False),
        yaxis=dict(title="", tickfont={"size":9,"color":"#94A3B8"}, gridcolor="#E2E8F0"),
        showlegend=False, bargap=0.05,
    )
    fig_hist.update_traces(marker_line_width=0)
    st.plotly_chart(fig_hist, width="stretch", config={"displayModeBar": False})

# ── 뉴스 목록 ──────────────────────────────────────────────
st.markdown('<div class="sec-header">뉴스 목록 (필터·메모)</div>', unsafe_allow_html=True)

f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
with f1:
    search = st.text_input("제목 검색", placeholder="키워드 입력...", label_visibility="collapsed")
with f2:
    sent_f = st.selectbox("감성", ["전체", "positive", "negative", "neutral"], label_visibility="collapsed")
with f3:
    cat_f  = st.selectbox("카테고리", ["전체"] + list(news_df["category"].unique()), label_visibility="collapsed")
with f4:
    sort_f = st.selectbox("정렬", ["최신순", "Impact 높은순", "Impact 낮은순"], label_visibility="collapsed")

filtered = news_df.copy()
if search:
    filtered = filtered[filtered["title"].str.contains(search, case=False, na=False)]
if sent_f != "전체":
    filtered = filtered[filtered["sentiment"] == sent_f]
if cat_f != "전체":
    filtered = filtered[filtered["category"] == cat_f]
if sort_f == "Impact 높은순":
    filtered = filtered.sort_values("impact_score", ascending=False)
elif sort_f == "Impact 낮은순":
    filtered = filtered.sort_values("impact_score", ascending=True)

st.caption(f"검색 결과: {len(filtered)}건")

for _, row in filtered.head(25).iterrows():
    sc = row["sentiment"]
    nc = {"positive": "#10B981", "negative": "#EF4444", "neutral": "#F59E0B"}.get(sc, "#94A3B8")
    ib = row["impact_score"]
    # Impact 높을수록 Purple
    if ib >= 10:
        ib_bg, ib_c = "#F3E8FF", "#7C3AED"
    elif ib >= 8:
        ib_bg, ib_c = "#FEF9EE", "#D97706"
    else:
        ib_bg, ib_c = "#F0FDF4", "#059669"
    kws = ", ".join(row["keywords"]) if isinstance(row["keywords"], list) else row["keywords"]

    with st.container():
        col_txt, col_act = st.columns([5, 1])
        with col_txt:
            st.markdown(f"""
            <div class="news-card" style="border-left-color:{nc};">
                <div class="nc-title">{row['title']}</div>
                <div class="nc-meta">
                    {row['source']} &nbsp;|&nbsp; {row['published_at']}
                    &nbsp;|&nbsp; {row['related_ticker']}
                    &nbsp;|&nbsp; 감성: <b style="color:{nc};">{sc}</b>
                </div>
                <div class="nc-score">
                    <span class="impact-badge" style="background:{ib_bg}; color:{ib_c};">
                        Impact {ib}
                    </span>
                    <span style="color:#94A3B8;">{row['category']}</span>
                </div>
                <div class="nc-tags">{kws}</div>
            </div>
            """, unsafe_allow_html=True)
        with col_act:
            if st.button("메모", key=f"memo_btn_{row['id']}", width="stretch"):
                st.session_state[f"memo_open_{row['id']}"] = not st.session_state.get(f"memo_open_{row['id']}", False)

        if st.session_state.get(f"memo_open_{row['id']}", False):
            st.text_area("담당자 메모", value=row.get("memo", ""),
                         placeholder="분석 의견, 후속 조치 등...",
                         height=70, key=f"memo_text_{row['id']}")
            sc1, sc2 = st.columns(2)
            with sc1:
                if st.button("저장", key=f"save_{row['id']}"):
                    st.success("저장 완료")
            with sc2:
                st.checkbox("Featured", key=f"feat_{row['id']}")

# ── 수동 뉴스 추가 ─────────────────────────────────────────
st.divider()
st.markdown('<div class="sec-header">수동 뉴스 추가</div>', unsafe_allow_html=True)
ma, mb = st.columns(2)
with ma:
    url_in   = st.text_input("URL", placeholder="https://...")
    title_in = st.text_input("제목")
    memo_in  = st.text_area("메모", height=80)
with mb:
    sent_in = st.selectbox("감성", ["positive", "negative", "neutral"])
    cat_in  = st.selectbox("카테고리", ["general", "stock", "voc", "earnings", "product"])
    tick_in = st.text_input("관련 종목 (티커)", placeholder="AMZN, CPNG, ...")

if st.button("추가하기", type="primary"):
    if title_in and url_in:
        st.success(f"추가 완료: {title_in}")
    else:
        st.warning("제목과 URL을 입력해주세요.")
