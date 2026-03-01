"""
날씨 데이터 서비스 — Open-Meteo(무료) 구현 / WeatherKit 설계 참조

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[WeatherKit 연동 설계 참고]
엔드포인트: https://weatherkit.apple.com/api/v1/weather/{lang}/{lat}/{lon}
인증       : JWT (ES256, Apple Developer Team ID + Key ID + Private Key)
요금       : 50만 콜/월 무료, 초과 시 $0.0001/콜
주요 응답  :
  currentWeather.pressure              (hPa, 해면기압)
  currentWeather.pressureTrend         (rising / falling / steady)
  forecastHourly.hours[].precipitationChance  (0.0~1.0)
  forecastNextHour.minutes[].precipitationIntensity  (한국 미지원)
  forecastHourly.hours[].temperature   (°C)
  forecastHourly.hours[].humidity      (0~1)
  forecastHourly.hours[].cloudCover    (0~1)
  forecastHourly.hours[].windSpeed     (km/h)
  forecastHourly.hours[].dewPoint      (°C)

[데이터 파이프라인]
Scheduler(5분) → fetch_weather() → transform → WeatherDB.upsert()
                                             ↘ Streamlit cache(TTL=300s)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from __future__ import annotations

import requests
from datetime import datetime, date

# ── WMO Weather Code 매핑 ─────────────────────────────
WMO_MAP: dict[int, str] = {
    0:  "맑음",
    1:  "대체로 맑음",
    2:  "구름 조금",
    3:  "흐림",
    45: "안개",
    48: "착빙성 안개",
    51: "약한 이슬비",
    53: "이슬비",
    55: "강한 이슬비",
    61: "약한 비",
    63: "비",
    65: "강한 비",
    71: "약한 눈",
    73: "눈",
    75: "강한 눈",
    77: "싸락눈",
    80: "약한 소나기",
    81: "소나기",
    82: "강한 소나기",
    85: "약한 눈소나기",
    86: "눈 소나기",
    95: "천둥번개",
    96: "우박 뇌우",
    99: "강한 우박 뇌우",
}

_WIND_DIRS = ["북", "북동", "동", "남동", "남", "남서", "서", "북서"]

# ── 기본 관측 지점 ─────────────────────────────────────
LOCATIONS: list[dict] = [
    {"city": "서울",   "lat": 37.5665, "lon": 126.9780},
    {"city": "부산",   "lat": 35.1796, "lon": 129.0756},
    {"city": "제주",   "lat": 33.4996, "lon": 126.5312},
    {"city": "대구",   "lat": 35.8714, "lon": 128.6014},
]


# ── 목업 데이터 (API 불가 시 폴백) ─────────────────────
def _make_mock() -> dict:
    now_h = datetime.now().hour
    hours = []
    for i in range(24):
        h = (now_h + i) % 24
        hours.append({
            "hour":      f"{h:02d}시",
            "temp":      15 + i % 8,
            "precip_pct": max(0, 30 + (i - 6) * 3) % 90,
            "condition": ["맑음", "구름 조금", "비", "구름 조금", "맑음"][i % 5],
            "pressure":  1013 - i // 4,
            "cloud":     40 + i % 20,
            "wind":      8 + i % 5,
        })
    daily_labels     = ["오늘", "화", "수", "목", "금", "토", "일"]
    daily_conditions = ["구름 조금", "비", "비", "대체로 맑음", "맑음", "구름 조금", "비"]
    daily_max        = [27, 22, 20, 25, 28, 26, 21]
    daily_min        = [18, 15, 14, 16, 18, 17, 14]
    daily_precip     = [30, 70, 80, 20, 10, 40, 65]
    return {
        "city":              "서울",
        "updated_at":        datetime.now().strftime("%H:%M"),
        "temp":              23,
        "feels_like":        21,
        "humidity":          65,
        "pressure":          1013,
        "pressure_trend":    "falling",
        "pressure_delta3h":  -1.5,
        "wind_speed":        12,
        "wind_dir":          "남서",
        "cloud_cover":       45,
        "precip_now":        0.0,
        "weather_code":      2,
        "condition":         "구름 조금",
        "next6h_precip_max": 30,
        "next24h_precip_max":60,
        "dew_point_spread":  5.2,
        "daily_temp_range":  9,
        "hourly":            hours,
        "daily": [
            {
                "label":     daily_labels[i],
                "date":      f"2026-03-{i+1:02d}",
                "condition": daily_conditions[i],
                "temp_max":  daily_max[i],
                "temp_min":  daily_min[i],
                "precip_pct":daily_precip[i],
                "pressure":  1013,
            }
            for i in range(7)
        ],
        "_is_mock": True,
    }


MOCK_WEATHER = _make_mock()


# ── Open-Meteo API 클라이언트 ──────────────────────────
_OM_URL = "https://api.open-meteo.com/v1/forecast"

_CURRENT_VARS = [
    "temperature_2m", "relative_humidity_2m", "apparent_temperature",
    "weather_code", "surface_pressure", "wind_speed_10m",
    "wind_direction_10m", "cloud_cover", "precipitation",
]
_HOURLY_VARS = [
    "temperature_2m", "precipitation_probability", "weather_code",
    "surface_pressure", "cloud_cover", "wind_speed_10m",
    "relative_humidity_2m", "dew_point_2m",
]
_DAILY_VARS = [
    "temperature_2m_max", "temperature_2m_min",
    "precipitation_probability_max", "weather_code",
    "surface_pressure_mean", "wind_speed_10m_max",
]


def fetch_weather(
    lat: float = 37.5665,
    lon: float = 126.9780,
    city: str = "서울",
    timeout: int = 8,
) -> dict:
    """
    Open-Meteo에서 현재 날씨 + 시간별 + 일별 예보 조회.

    실패(네트워크 오류, 타임아웃) 시 MOCK_WEATHER 반환.
    반환값 구조(WeatherKit의 currentWeather 필드와 대응):
      temp              ↔ currentWeather.temperature
      pressure          ↔ currentWeather.pressure
      pressure_trend    ↔ currentWeather.pressureTrend
      humidity          ↔ currentWeather.humidity
      wind_speed        ↔ currentWeather.windSpeed
      next6h_precip_max ↔ forecastHourly.hours[0..5].precipitationChance(max)
    """
    try:
        r = requests.get(
            _OM_URL,
            params={
                "latitude":  lat,
                "longitude": lon,
                "current":   _CURRENT_VARS,
                "hourly":    _HOURLY_VARS,
                "daily":     _DAILY_VARS,
                "timezone":  "Asia/Seoul",
                "forecast_days": 7,
            },
            timeout=timeout,
        )
        r.raise_for_status()
        raw = r.json()
    except Exception:
        mock = _make_mock()
        mock["city"] = city
        return mock

    return _transform(raw, city)


def _transform(raw: dict, city: str) -> dict:
    cur   = raw["current"]
    hourly = raw["hourly"]
    daily  = raw["daily"]

    wcode = cur["weather_code"]
    cond  = WMO_MAP.get(wcode, "알 수 없음")

    cur_idx = _current_hour_idx(hourly["time"])

    # 기압 추세 (3시간 전 대비)
    hp           = hourly["surface_pressure"]
    trend, delta = _pressure_trend(hp, cur_idx)

    # 다음 6h / 24h 최대 강수확률
    pp       = hourly["precipitation_probability"]
    next6h   = int(max(pp[cur_idx: cur_idx + 6]))  if len(pp) > cur_idx + 6  else 0
    next24h  = int(max(pp[cur_idx: cur_idx + 24])) if len(pp) > cur_idx + 24 else 0

    # 이슬점 스프레드 (온도 - 이슬점, 작을수록 포화에 가까움)
    t2m  = hourly["temperature_2m"]
    dew  = hourly["dew_point_2m"]
    dp_spread = round(t2m[cur_idx] - dew[cur_idx], 1) if len(dew) > cur_idx else 10.0

    # 일교차
    d_max = daily["temperature_2m_max"]
    d_min = daily["temperature_2m_min"]
    temp_range = round(d_max[0] - d_min[0], 1) if d_max and d_min else 0.0

    return {
        "city":              city,
        "updated_at":        datetime.now().strftime("%H:%M"),
        "temp":              round(cur["temperature_2m"]),
        "feels_like":        round(cur["apparent_temperature"]),
        "humidity":          cur["relative_humidity_2m"],
        "pressure":          round(cur["surface_pressure"]),
        "pressure_trend":    trend,
        "pressure_delta3h":  round(delta, 1),
        "wind_speed":        round(cur["wind_speed_10m"]),
        "wind_dir":          _wind_dir(cur["wind_direction_10m"]),
        "cloud_cover":       cur["cloud_cover"],
        "precip_now":        cur["precipitation"],
        "weather_code":      wcode,
        "condition":         cond,
        "next6h_precip_max": next6h,
        "next24h_precip_max":next24h,
        "dew_point_spread":  dp_spread,
        "daily_temp_range":  temp_range,
        "hourly":            _parse_hourly(hourly, cur_idx),
        "daily":             _parse_daily(daily),
        "_is_mock":          False,
    }


# ── 내부 헬퍼 ─────────────────────────────────────────

def _current_hour_idx(time_list: list[str]) -> int:
    now_str = datetime.now().strftime("%Y-%m-%dT%H:00")
    try:
        return time_list.index(now_str)
    except ValueError:
        return 0


def _pressure_trend(hp: list[float], idx: int) -> tuple[str, float]:
    if idx < 3 or len(hp) <= idx:
        return "steady", 0.0
    delta = hp[idx] - hp[max(0, idx - 3)]
    if delta <= -2.0:
        return "falling", delta
    elif delta >= 2.0:
        return "rising", delta
    return "steady", delta


def _wind_dir(deg: float) -> str:
    return _WIND_DIRS[int((deg + 22.5) / 45) % 8]


def _parse_hourly(h: dict, cur_idx: int, hours: int = 24) -> list[dict]:
    result = []
    times = h["time"]
    end   = min(cur_idx + hours, len(times))
    for i in range(cur_idx, end):
        t    = datetime.fromisoformat(times[i])
        code = h["weather_code"][i]
        cond = WMO_MAP.get(code, "알 수 없음")
        result.append({
            "hour":      "지금" if i == cur_idx else t.strftime("%H시"),
            "temp":      round(h["temperature_2m"][i]),
            "precip_pct":h["precipitation_probability"][i],
            "condition": cond,
            "pressure":  round(h["surface_pressure"][i]),
            "cloud":     h["cloud_cover"][i],
            "wind":      round(h["wind_speed_10m"][i]),
        })
    return result


def _parse_daily(d: dict) -> list[dict]:
    DAY_KR = ["월", "화", "수", "목", "금", "토", "일"]
    result = []
    for i, date_str in enumerate(d["time"]):
        dt    = date.fromisoformat(date_str)
        code  = d["weather_code"][i]
        cond  = WMO_MAP.get(code, "알 수 없음")
        label = "오늘" if i == 0 else ("내일" if i == 1 else DAY_KR[dt.weekday()])
        pm    = d["surface_pressure_mean"]
        result.append({
            "label":     label,
            "date":      date_str,
            "condition": cond,
            "temp_max":  round(d["temperature_2m_max"][i]),
            "temp_min":  round(d["temperature_2m_min"][i]),
            "precip_pct":d["precipitation_probability_max"][i],
            "pressure":  round(pm[i]) if pm and pm[i] is not None else None,
        })
    return result
