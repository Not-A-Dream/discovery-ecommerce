"""
Discovery E-Commerce Intelligence — 긍정 리뷰 티커 바
008_best-ecommerce-review DB에서 실제 고객 긍정 리뷰를 가져와
각 대시보드 상단에 흐르는 배너로 표시합니다.

로딩 우선순위:
  1. data/positive_reviews.json  (Docker 환경 / 스냅샷)
  2. 008_best-ecommerce-review/review.db  (호스트 직접 실행)
  3. 내장 폴백 리뷰
"""
import sqlite3
import json
import re
import random
from pathlib import Path

import streamlit as st

# ── 경로 설정 ───────────────────────────────────────────────
_HERE       = Path(__file__).resolve().parent.parent        # streamlit/
_JSON_PATH  = _HERE / "data" / "positive_reviews.json"     # 우선 로드
_REVIEW_DB  = Path(r"C:\Discovery\Land\Data_Analysis\008_best-ecommerce-review\review.db")

# ── 긍정 키워드 (filter_rules.py 기준) ─────────────────────
_POSITIVE_KW = [
    "감사", "고마워", "고맙", "최고", "따뜻", "감동", "행복",
    "좋아", "추천", "강추", "만족", "대만족", "완벽", "훌륭",
]

# ── 제외 키워드 ─────────────────────────────────────────────
_EXCLUDE_KW = [
    "환불", "불량", "파손", "최악", "화남", "짜증", "실망",
    "전두환", "시발", "병신",
]

# ── 플랫폼 아이콘 ───────────────────────────────────────────
_PLATFORM = {
    "쿠팡":       "🛍️ 쿠팡",
    "11번가":     "1️⃣ 11번가",
    "지마켓":     "🏪 지마켓",
    "무신사":     "👗 무신사",
    "네이버쇼핑": "🛒 네이버쇼핑",
    "당근마켓":   "🥕 당근마켓",
}


# ── 데이터 로드 ─────────────────────────────────────────────

def _get_reviews(n: int = 10) -> list[dict]:
    """긍정 리뷰 추출 (JSON 스냅샷 → DB → 폴백 순)."""
    # ① JSON 스냅샷 (Docker 컨테이너 환경)
    if _JSON_PATH.exists():
        try:
            with open(_JSON_PATH, encoding="utf-8") as f:
                all_reviews = json.load(f)
            if all_reviews:
                return random.sample(all_reviews, min(n, len(all_reviews)))
        except Exception:
            pass

    # ② 호스트 직접 실행 시 원본 DB
    if not _REVIEW_DB.exists():
        return _fallback()

    try:
        conn = sqlite3.connect(_REVIEW_DB)
        pos_cond = " OR ".join([f'review_content LIKE "%{kw}%"' for kw in _POSITIVE_KW])
        exc_cond = " AND ".join([f'review_content NOT LIKE "%{kw}%"' for kw in _EXCLUDE_KW])

        sql = f"""
            SELECT review_content, rating, product_category, author_masked
            FROM raw_reviews
            WHERE rating >= 4.0
              AND ({pos_cond})
              AND {exc_cond}
              AND LENGTH(review_content) BETWEEN 15 AND 75
            ORDER BY RANDOM()
            LIMIT {n * 2}
        """
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        conn.close()

        reviews = []
        seen = set()
        for content, rating, category, author in rows:
            # 중복·이모지 과다 제거
            clean = re.sub(r"[^\w\s가-힣.,!?~♡❤~^ㅎㅋ]+", "", content).strip()
            clean = re.sub(r"[!~]{3,}", "!", clean).strip()
            if not clean or clean in seen or len(clean) < 10:
                continue
            seen.add(clean)
            reviews.append({
                "content":  clean,
                "rating":   min(5, max(1, int(rating or 5))),
                "platform": _PLATFORM.get(category, f"🛒 {category}" if category else "이커머스"),
                "author":   author or "익명",
            })
            if len(reviews) >= n:
                break

        return reviews if reviews else _fallback()

    except Exception:
        return _fallback()


def _fallback() -> list[dict]:
    """DB 연결 실패 시 대체 리뷰."""
    return [
        {"content": "배송이 너무 빠르고 포장도 꼼꼼해서 감사해요!", "rating": 5, "platform": "🛍️ 쿠팡",       "author": "김*"},
        {"content": "가격 대비 최고의 품질! 강력 추천합니다",         "rating": 5, "platform": "1️⃣ 11번가",   "author": "이*"},
        {"content": "정말 만족스러운 구매였어요. 또 이용할게요",       "rating": 5, "platform": "🛒 네이버쇼핑", "author": "박*"},
        {"content": "완벽한 제품이에요. 주변에도 추천했어요!",         "rating": 5, "platform": "🏪 지마켓",     "author": "최*"},
        {"content": "감동적인 서비스! 다음에도 꼭 이용하겠습니다",     "rating": 5, "platform": "👗 무신사",     "author": "정*"},
        {"content": "배송도 빠르고 상품도 딱 원하던 거예요. 최고!",    "rating": 5, "platform": "🥕 당근마켓",   "author": "한*"},
    ]


# ── 렌더링 ──────────────────────────────────────────────────

@st.cache_data(ttl=1800, show_spinner=False)   # 30분마다 새 리뷰 세트
def _cached_reviews() -> list[dict]:
    return _get_reviews(10)


def render_review_ticker(label: str = "🌟 고객 긍정 리뷰"):
    """
    각 대시보드 상단에 흐르는 긍정 리뷰 티커 바를 렌더링합니다.

    사용법:
        from components.review_ticker import render_review_ticker
        render_review_ticker()
    """
    reviews = _cached_reviews()

    # ── 티커 아이템 HTML 생성 ──────────────────────────────
    items_html = ""
    for r in reviews:
        stars   = "★" * r["rating"] + "☆" * (5 - r["rating"])
        content = (r["content"]
                   .replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;")
                   .replace('"', "&quot;"))
        items_html += f"""
        <span class="rt-item">
            <span class="rt-platform">{r['platform']}</span>
            <span class="rt-stars">{stars}</span>
            <span class="rt-quote">"{content}"</span>
            <span class="rt-author">— {r['author']}</span>
            <span class="rt-sep">│</span>
        </span>"""

    # 무한 루프를 위해 2회 반복
    ticker_content = items_html + items_html

    html = f"""
<style>
/* ── 티커 래퍼 ─────────────────────────────────────── */
.rt-wrap {{
    background: linear-gradient(90deg, #00C4C4 0%, #4F8EF7 50%, #8B5CF6 100%);
    border-radius: 10px;
    padding: 0;
    margin-bottom: 18px;
    overflow: hidden;
    box-shadow: 0 3px 12px rgba(0,196,196,0.20);
    display: flex;
    align-items: stretch;
    min-height: 42px;
}}

/* ── 라벨 배지 ─────────────────────────────────────── */
.rt-label {{
    background: rgba(0,0,0,0.22);
    color: #fff;
    font-size: 11.5px;
    font-weight: 800;
    letter-spacing: 0.04em;
    white-space: nowrap;
    display: flex;
    align-items: center;
    padding: 0 14px;
    border-radius: 10px 0 0 10px;
    flex-shrink: 0;
    border-right: 1px solid rgba(255,255,255,0.2);
}}

/* ── 스크롤 트랙 ────────────────────────────────────── */
.rt-track-outer {{
    overflow: hidden;
    flex: 1;
    display: flex;
    align-items: center;
}}
.rt-track {{
    display: inline-flex;
    align-items: center;
    white-space: nowrap;
    animation: rt-scroll 80s linear infinite;
    padding: 0 10px;
}}
.rt-track:hover {{
    animation-play-state: paused;
    cursor: default;
}}

/* ── 티커 아이템 ────────────────────────────────────── */
.rt-item {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 0 18px;
    color: #fff;
    font-size: 13px;
    line-height: 1.4;
}}
.rt-platform {{
    background: rgba(255,255,255,0.18);
    border-radius: 20px;
    padding: 2px 9px;
    font-size: 11.5px;
    font-weight: 600;
    white-space: nowrap;
    flex-shrink: 0;
}}
.rt-stars {{
    font-size: 11px;
    color: #FFD700;
    letter-spacing: 1px;
    flex-shrink: 0;
}}
.rt-quote {{
    font-style: italic;
    opacity: 0.95;
    max-width: 320px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}}
.rt-author {{
    font-size: 11px;
    opacity: 0.70;
    white-space: nowrap;
    flex-shrink: 0;
}}
.rt-sep {{
    color: rgba(255,255,255,0.30);
    font-size: 20px;
    margin: 0 6px;
    flex-shrink: 0;
}}

/* ── 스크롤 애니메이션 ─────────────────────────────── */
@keyframes rt-scroll {{
    0%   {{ transform: translateX(0); }}
    100% {{ transform: translateX(-50%); }}
}}
</style>

<div class="rt-wrap">
    <div class="rt-label">{label}</div>
    <div class="rt-track-outer">
        <div class="rt-track">{ticker_content}</div>
    </div>
</div>
"""
    st.markdown(html, unsafe_allow_html=True)
