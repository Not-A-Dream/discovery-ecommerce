"""
기상캐스터형 한국어 브리핑 생성 엔진

입력: fetch_weather() 반환 dict
출력: {
    "headline":    str   — 오늘 한 줄 요약
    "body":        list[str]  — 근거 문장 2~4개
    "advisory":    str | None — 주의 권고 (있을 때만)
    "uncertainty": str   — 낮음 / 보통 / 높음
    "confidence":  int   — 0~100
}
"""
from __future__ import annotations


# ── 규칙 상수 ─────────────────────────────────────────

_PRECIP_HIGH  = 60   # % 이상 → 강한 가능성
_PRECIP_MED   = 35   # % 이상 → 가능성 있음
_PRESSURE_FAST_FALL = -3.0   # hPa/3h 이하 → 빠른 하강
_DP_SPREAD_WET = 3.0  # °C 이하 → 대기 포화에 가까움
_WIND_STRONG  = 30   # km/h 이상 → 강풍
_TEMP_HOT     = 30   # °C 이상 → 폭염
_TEMP_COLD    = 3    # °C 이하 → 한파 주의
_RANGE_BIG    = 12   # °C 이상 → 일교차 큼


def generate_briefing(w: dict) -> dict:
    """날씨 dict → 캐스터 브리핑 dict."""
    p6  = w.get("next6h_precip_max", 0)
    p24 = w.get("next24h_precip_max", 0)
    trend      = w.get("pressure_trend", "steady")
    delta3h    = w.get("pressure_delta3h", 0.0)
    dp_spread  = w.get("dew_point_spread", 10.0)
    humidity   = w.get("humidity", 50)
    wind       = w.get("wind_speed", 0)
    temp       = w.get("temp", 20)
    temp_range = w.get("daily_temp_range", 0)
    wcode      = w.get("weather_code", 0)
    cloud      = w.get("cloud_cover", 0)
    pressure   = w.get("pressure", 1013)

    sentences: list[str] = []
    advisory: str | None = None
    penalty = 0  # 불확실성 점수 (높을수록 불확실)

    # ── ① 강수 가능성 ─────────────────────────────────
    if p6 >= _PRECIP_HIGH:
        precip_sent = f"다음 6시간 이내 비가 내릴 가능성이 높습니다 ({p6}%)."
        advisory = "우산을 꼭 챙기세요."
        penalty += 10
    elif p6 >= _PRECIP_MED:
        precip_sent = f"오후 들어 비가 올 수 있으니 주의가 필요합니다 ({p6}%)."
        advisory = "외출 시 가벼운 우산을 지참하면 좋겠습니다."
        penalty += 5
    elif p24 >= _PRECIP_HIGH:
        precip_sent = f"오늘 밤 이후로 비 소식이 있습니다 (24h 최대 {p24}%)."
        penalty += 5
    else:
        precip_sent = "당분간 강수 없이 맑은 날씨가 이어지겠습니다."
    sentences.append(precip_sent)

    # ── ② 기압 추세 ───────────────────────────────────
    if trend == "falling" and delta3h <= _PRESSURE_FAST_FALL:
        sentences.append(
            f"기압이 3시간 만에 {abs(delta3h):.1f}hPa 빠르게 떨어지고 있어 "
            "날씨 변화가 예상됩니다."
        )
        penalty += 15
    elif trend == "falling":
        sentences.append(
            f"기압이 완만하게 하강 중({delta3h:+.1f}hPa/3h)으로 "
            "구름이 늘어날 가능성이 있습니다."
        )
        penalty += 5
    elif trend == "rising":
        sentences.append(
            f"기압이 오르고 있어({delta3h:+.1f}hPa/3h) "
            "점차 날씨가 개선될 전망입니다."
        )
    else:
        sentences.append(
            f"기압({pressure}hPa)이 안정적으로 유지되고 있습니다."
        )

    # ── ③ 이슬점 스프레드 / 습도 ──────────────────────
    if dp_spread <= _DP_SPREAD_WET:
        sentences.append(
            f"대기가 포화에 가까워(이슬점 차 {dp_spread}°C) "
            "약한 자극에도 비가 발생할 수 있습니다."
        )
        penalty += 10
    elif humidity >= 80:
        sentences.append(
            f"습도가 {humidity}%로 높아 불쾌지수가 높겠습니다."
        )
        penalty += 3

    # ── ④ 소나기·뇌우·눈 (WMO code) ──────────────────
    if wcode in (80, 81, 82):
        sentences.append("소나기성 강수가 예상되어 짧고 강한 비에 주의하세요.")
        penalty += 10
    elif wcode in (95, 96, 99):
        sentences.append("천둥번개를 동반한 뇌우가 예상됩니다. 야외 활동을 자제하세요.")
        advisory = "낙뢰 위험 — 야외 활동 자제."
        penalty += 20
    elif wcode in (71, 73, 75, 77, 85, 86):
        sentences.append("눈이 내릴 전망입니다. 도로 결빙에 주의하세요.")
        advisory = "도로 결빙 주의."
        penalty += 8

    # ── ⑤ 기온·체감 권고 ──────────────────────────────
    if temp >= _TEMP_HOT:
        sentences.append(
            f"기온이 {temp}°C로 폭염에 가깝습니다. "
            "충분한 수분 섭취와 야외 활동 자제를 권장합니다."
        )
        advisory = advisory or "폭염 주의 — 충분한 수분 섭취."
    elif temp <= _TEMP_COLD:
        sentences.append(
            f"기온이 {temp}°C까지 떨어져 한파에 가깝습니다. "
            "보온에 유의하세요."
        )
        advisory = advisory or "한파 주의 — 보온 필수."

    # ── ⑥ 일교차 ──────────────────────────────────────
    if temp_range >= _RANGE_BIG:
        sentences.append(
            f"오늘 일교차가 {temp_range}°C로 커서 "
            "옷을 여러 겹 입는 것을 권장합니다."
        )

    # ── ⑦ 강풍 ────────────────────────────────────────
    if wind >= _WIND_STRONG:
        sentences.append(
            f"바람이 {wind}km/h로 강하게 불고 있습니다. "
            "간판·입간판 전도에 주의하세요."
        )
        advisory = advisory or f"강풍 주의 ({wind}km/h)."

    # ── 헤드라인 생성 ─────────────────────────────────
    headline = _make_headline(w, p6, trend, wcode, temp)

    # ── 불확실성 등급 ─────────────────────────────────
    if penalty <= 5:
        uncertainty, confidence = "낮음", min(95, 90 - penalty)
    elif penalty <= 15:
        uncertainty, confidence = "보통", min(80, 75 - penalty // 2)
    else:
        uncertainty, confidence = "높음", max(40, 60 - penalty)

    return {
        "headline":    headline,
        "body":        sentences[:4],   # 최대 4문장
        "advisory":    advisory,
        "uncertainty": uncertainty,
        "confidence":  confidence,
    }


def _make_headline(w: dict, p6: int, trend: str, wcode: int, temp: int) -> str:
    city  = w.get("city", "오늘")
    cond  = w.get("condition", "맑음")
    daily = w.get("daily", [])
    d_max = daily[0].get("temp_max", temp) if daily else temp
    d_min = daily[0].get("temp_min", temp - 5) if daily else temp - 5

    if wcode in (95, 96, 99):
        return f"{city}, 천둥번개 동반 뇌우 — 야외 주의 (최고 {d_max}°C)"
    if wcode in (71, 73, 75):
        return f"{city}, 오늘 눈 소식 — 도로 결빙 주의 (최고 {d_max}°C)"
    if p6 >= 60:
        return f"{city}, 오후 비 예상 — 우산 필수 (최고 {d_max}°C / 최저 {d_min}°C)"
    if p6 >= 35:
        return f"{city}, {cond} — 오후 소나기 가능 (최고 {d_max}°C)"
    if trend == "falling":
        return f"{city}, {cond}이나 기압 하강 중 (최고 {d_max}°C / 최저 {d_min}°C)"
    if temp >= 30:
        return f"{city}, 폭염 주의 — 체감온도 {w.get('feels_like', temp)}°C"
    if temp <= 3:
        return f"{city}, 한파 주의 — 체감온도 {w.get('feels_like', temp)}°C"
    return f"{city}, {cond} — 최고 {d_max}°C / 최저 {d_min}°C"
