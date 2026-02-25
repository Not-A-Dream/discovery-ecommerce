"""
Signal Stock — 이커머스 주요 종목 주가 신호 모니터링
클린 라이트 테마 | 민트 + 퍼플 액센트
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from data.db_data import load_stock_data, load_news_articles
from components.review_ticker import render_review_ticker

st.set_page_config(page_title="Signal Stock | Discovery", page_icon="S", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #F8FAFC; }
[data-testid="stSidebar"] { background-color: #FFFFFF; border-right: 1px solid #E2E8F0; }
.block-container { padding: 4.5rem 1.5rem 1rem !important; }
.sec-header {
    border-left: 4px solid #00C4C4;
    background: #F0FFFE;
    color: #0F172A;
    padding: 6px 14px;
    border-radius: 0 6px 6px 0;
    font-weight: 700; font-size: 0.88rem; margin-bottom: 10px;
}
hr { border-color: #E2E8F0 !important; }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=180)
def load():
    return load_stock_data(), load_news_articles(60)

@st.cache_data(ttl=180)
def make_price_history(ticker: str, days: int = 30):
    np.random.seed(hash(ticker) % 2**31)
    base = {"AMZN": 190, "CPNG": 22.5, "SHOP": 100, "BABA": 86,
            "EBAY": 54, "ETSY": 68, "JD": 32, "PDD": 145,
            "NAVER": 195, "KRKAO": 42}.get(ticker, 100)
    dates = [datetime.now() - timedelta(days=i) for i in range(days, 0, -1)]
    prices = [base]
    for _ in range(days - 1):
        prices.append(round(prices[-1] * (1 + np.random.normal(0, 0.018)), 2))
    return pd.DataFrame({"date": [d.strftime("%Y-%m-%d") for d in dates], "price": prices})


stk, news = load()

# ── 긍정 리뷰 티커 ─────────────────────────────────────────
render_review_ticker()

# ── 헤더 ───────────────────────────────────────────────────
st.markdown("""
<h1 style="color:#0F172A; font-size:1.5rem; font-weight:800; margin-bottom:4px;">
    Signal Stock — 이커머스 주가 신호 모니터링
</h1>
<p style="color:#64748B; font-size:0.79rem; margin:0 0 14px;">
    yfinance 실시간 수집 &nbsp;|&nbsp; 20개 종목 &nbsp;|&nbsp; 이상 변동 알림 &nbsp;|&nbsp; 뉴스 연계
</p>
""", unsafe_allow_html=True)

# ── 이상 신호 배너 ─────────────────────────────────────────
alerts_df = stk[stk["signal_type"].isin(["alert_up", "alert_down"])]
if not alerts_df.empty:
    badges = " &nbsp; ".join(
        f'<span style="background:{"#DCFCE7" if r.change_pct > 0 else "#FEF2F2"}; '
        f'color:{"#059669" if r.change_pct > 0 else "#DC2626"}; '
        f'padding:2px 9px; border-radius:12px; font-size:0.8rem; font-weight:700;">'
        f'{r.ticker} {r.change_pct:+.1f}%</span>'
        for _, r in alerts_df.iterrows()
    )
    st.markdown(f"""
    <div style="background:#F0FFFE; border:1px solid #00C4C4; border-radius:8px;
                padding:9px 16px; margin-bottom:16px; font-size:0.83rem; color:#0F172A;">
        <b style="color:#00C4C4;">이상 신호 감지</b> &nbsp; {badges}
    </div>
    """, unsafe_allow_html=True)

# ── ROW 1 — 종목 카드 ──────────────────────────────────────
st.markdown('<div class="sec-header">실시간 종목 신호</div>', unsafe_allow_html=True)

cols = st.columns(5)
for i, (_, row) in enumerate(stk.iterrows()):
    chg = row["change_pct"]
    sig = row["signal_type"]
    c   = "#10B981" if chg > 0 else "#EF4444" if chg < 0 else "#94A3B8"
    arrow = "↑" if chg > 0 else "↓" if chg < 0 else "—"
    if sig == "alert_up":
        bg, border = "#F0FDF4", "#10B981"
    elif sig == "alert_down":
        bg, border = "#FEF2F2", "#EF4444"
    else:
        bg, border = "#FFFFFF", "#E2E8F0"

    with cols[i % 5]:
        st.markdown(f"""
        <div style="background:{bg}; border:1px solid {border}; border-radius:10px;
                    padding:12px 10px; margin:4px 0; text-align:center;
                    box-shadow:0 1px 3px rgba(0,0,0,0.05);">
            <div style="color:#94A3B8; font-size:0.7rem;">{row['name']}</div>
            <div style="color:#0F172A; font-weight:800; font-size:1.05rem; margin:2px 0;">{row['ticker']}</div>
            <div style="color:{c}; font-size:1.2rem; font-weight:700;">{chg:+.1f}% {arrow}</div>
            <div style="color:#64748B; font-size:0.71rem;">${row['price']:.2f}</div>
        </div>
        """, unsafe_allow_html=True)

# ── ROW 2 — 상세 차트 ──────────────────────────────────────
st.markdown('<div class="sec-header" style="margin-top:16px;">종목 상세 차트</div>',
            unsafe_allow_html=True)

ticker_sel = st.selectbox(
    "종목 선택", stk["ticker"].tolist(),
    format_func=lambda t: f"{t} — {stk[stk['ticker']==t]['name'].values[0]}",
    label_visibility="collapsed",
)
hist    = make_price_history(ticker_sel, 30)
sel_row = stk[stk["ticker"] == ticker_sel].iloc[0]

ch_a, ch_b = st.columns([3, 1])

with ch_a:
    fig_px = go.Figure()
    fig_px.add_trace(go.Scatter(
        x=hist["date"], y=hist["price"],
        mode="lines",
        line=dict(color="#00C4C4", width=2.5),
        fill="tozeroy",
        fillcolor="rgba(0,196,196,0.08)",
        name=ticker_sel,
    ))
    hist["ma7"] = hist["price"].rolling(7).mean()
    fig_px.add_trace(go.Scatter(
        x=hist["date"], y=hist["ma7"],
        mode="lines",
        line=dict(color="#8B5CF6", width=1.5, dash="dot"),
        name="MA7",
    ))
    fig_px.update_layout(
        paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
        height=240, margin=dict(t=10, b=30, l=50, r=10),
        xaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, showgrid=False),
        yaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, gridcolor="#E2E8F0"),
        legend=dict(font={"size":10,"color":"#475569"}, bgcolor="rgba(0,0,0,0)"),
        hovermode="x unified",
    )
    st.plotly_chart(fig_px, width="stretch", config={"displayModeBar": False})

with ch_b:
    chg = sel_row["change_pct"]
    c   = "#10B981" if chg > 0 else "#EF4444"
    st.markdown(f"""
    <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px;
                padding:16px; text-align:center; box-shadow:0 1px 3px rgba(0,0,0,0.06);">
        <div style="color:#94A3B8; font-size:0.74rem;">{sel_row['name']}</div>
        <div style="color:#0F172A; font-size:1.9rem; font-weight:800; margin:6px 0;">
            ${sel_row['price']:.2f}
        </div>
        <div style="color:{c}; font-size:1.3rem; font-weight:700;">
            {chg:+.1f}% {'↑' if chg>0 else '↓'}
        </div>
        <hr style="border-color:#E2E8F0; margin:10px 0;">
        <div style="font-size:0.73rem; color:#64748B; text-align:left; line-height:2.0;">
            지역: {sel_row['region']}<br>
            뉴스: {sel_row['news_count']}건<br>
            시가총액: ${sel_row['market_cap']/1e9:.1f}B<br>
            <span style="color:#8B5CF6; font-weight:600;">{sel_row['signal_type'].replace('_',' ').title()}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

# ── ROW 3 — 관련 뉴스 ──────────────────────────────────────
st.markdown(f'<div class="sec-header" style="margin-top:16px;">{ticker_sel} 관련 뉴스</div>',
            unsafe_allow_html=True)

rel_news = news[news["related_ticker"] == ticker_sel].head(6)
if rel_news.empty:
    st.caption("관련 뉴스가 없습니다.")
else:
    for _, row in rel_news.iterrows():
        nc  = {"positive": "#10B981", "negative": "#EF4444", "neutral": "#F59E0B"}.get(row["sentiment"], "#94A3B8")
        kws = ", ".join(row["keywords"]) if isinstance(row["keywords"], list) else row["keywords"]
        st.markdown(f"""
        <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-left:3px solid {nc};
                    border-radius:8px; padding:11px 14px; margin:5px 0;
                    box-shadow:0 1px 2px rgba(0,0,0,0.04);">
            <div style="font-weight:700; color:#0F172A; font-size:0.85rem;">{row['title']}</div>
            <div style="font-size:0.73rem; color:#64748B; margin-top:4px;">
                {row['source']} &nbsp;|&nbsp; {row['published_at']}
                &nbsp;|&nbsp; Impact <b style="color:#8B5CF6;">{row['impact_score']}</b>
                &nbsp;|&nbsp; <b style="color:{nc};">{row['sentiment']}</b>
            </div>
            <div style="font-size:0.7rem; color:#94A3B8; margin-top:3px;">{kws}</div>
        </div>
        """, unsafe_allow_html=True)

# ── ROW 4 — 변동률 히트맵 ──────────────────────────────────
st.markdown('<div class="sec-header" style="margin-top:16px;">종목별 변동률</div>',
            unsafe_allow_html=True)

fig_bar = go.Figure(go.Bar(
    x=stk["ticker"],
    y=stk["change_pct"],
    text=[f"{v:+.1f}%" for v in stk["change_pct"]],
    textposition="outside",
    textfont={"size": 10, "color": "#475569"},
    marker_color=[
        "#10B981" if v > 3 else "#34D399" if v > 0 else "#EF4444" if v < -3 else "#FCA5A5"
        for v in stk["change_pct"]
    ],
    hovertemplate="%{x}: %{y:+.2f}%<extra></extra>",
))
fig_bar.add_hline(y=0, line_color="#E2E8F0", line_width=1)
fig_bar.update_layout(
    paper_bgcolor="rgba(255,255,255,0.95)", plot_bgcolor="rgba(248,250,252,0.5)",
    height=220, margin=dict(t=10, b=30, l=40, r=10),
    xaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, showgrid=False),
    yaxis=dict(tickfont={"size":9,"color":"#94A3B8"}, gridcolor="#E2E8F0", zeroline=False),
    showlegend=False,
)
st.plotly_chart(fig_bar, width="stretch", config={"displayModeBar": False})
