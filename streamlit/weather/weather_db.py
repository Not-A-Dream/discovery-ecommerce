"""
날씨 데이터 DB 스키마 & 저장 헬퍼

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[테이블 구조]

weather_locations       — 관측 지점 목록
  id          INTEGER PK
  city        TEXT UNIQUE       예: '서울'
  lat         REAL              예: 37.5665
  lon         REAL              예: 126.9780
  timezone    TEXT DEFAULT 'Asia/Seoul'
  active      INTEGER DEFAULT 1

weather_current         — 현재 날씨 스냅샷 (5분마다 upsert)
  id              INTEGER PK
  location_id     INTEGER FK → weather_locations.id
  observed_at     TEXT          ISO8601, Asia/Seoul
  temp            REAL          °C
  feels_like      REAL          °C
  humidity        INTEGER       %
  pressure        REAL          hPa (해면기압)
  pressure_trend  TEXT          rising / falling / steady
  pressure_delta3h REAL         3시간 기압 변화 (hPa)
  wind_speed      REAL          km/h
  wind_dir        TEXT          예: '남서'
  cloud_cover     INTEGER       %
  precip_now      REAL          mm/h
  weather_code    INTEGER       WMO code
  condition       TEXT          한국어 설명
  dew_point_spread REAL         기온-이슬점 (°C), 작을수록 포화
  next6h_precip   INTEGER       다음 6h 최대 강수확률 (%)
  next24h_precip  INTEGER       다음 24h 최대 강수확률 (%)

weather_hourly          — 시간별 예보 (1시간마다 덮어쓰기)
  id              INTEGER PK
  location_id     INTEGER FK
  fetched_at      TEXT          조회 시각
  forecast_hour   TEXT          예보 대상 시각 (ISO8601)
  temp            REAL
  precip_pct      INTEGER       강수확률 %
  weather_code    INTEGER
  pressure        REAL
  cloud_cover     INTEGER
  wind_speed      REAL
  humidity        INTEGER

weather_daily           — 일별 예보 (1일마다 덮어쓰기)
  id              INTEGER PK
  location_id     INTEGER FK
  fetched_at      TEXT
  forecast_date   TEXT          예보 날짜 YYYY-MM-DD
  temp_max        REAL
  temp_min        REAL
  precip_pct_max  INTEGER       일 최대 강수확률 %
  weather_code    INTEGER
  pressure_mean   REAL
  wind_max        REAL

[인덱스]
  weather_current(location_id, observed_at DESC)
  weather_hourly(location_id, forecast_hour)
  weather_daily(location_id, forecast_date)

[운영 전환 시 PostgreSQL 대응]
  SQLite의 INTEGER PK AUTOINCREMENT → SERIAL / BIGSERIAL
  TEXT(ISO8601) → TIMESTAMPTZ
  Timescale 확장: weather_current를 hypertable로 변환
    SELECT create_hypertable('weather_current', 'observed_at');
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from datetime import datetime

_DEFAULT_DB = Path(__file__).parent.parent / "db" / "discovery.db"

DDL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS weather_locations (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    city      TEXT    NOT NULL UNIQUE,
    lat       REAL    NOT NULL,
    lon       REAL    NOT NULL,
    timezone  TEXT    NOT NULL DEFAULT 'Asia/Seoul',
    active    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS weather_current (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    location_id      INTEGER NOT NULL REFERENCES weather_locations(id),
    observed_at      TEXT    NOT NULL,
    temp             REAL,
    feels_like       REAL,
    humidity         INTEGER,
    pressure         REAL,
    pressure_trend   TEXT,
    pressure_delta3h REAL,
    wind_speed       REAL,
    wind_dir         TEXT,
    cloud_cover      INTEGER,
    precip_now       REAL,
    weather_code     INTEGER,
    condition        TEXT,
    dew_point_spread REAL,
    next6h_precip    INTEGER,
    next24h_precip   INTEGER
);
CREATE INDEX IF NOT EXISTS idx_wc_loc_time
    ON weather_current(location_id, observed_at DESC);

CREATE TABLE IF NOT EXISTS weather_hourly (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    location_id   INTEGER NOT NULL REFERENCES weather_locations(id),
    fetched_at    TEXT    NOT NULL,
    forecast_hour TEXT    NOT NULL,
    temp          REAL,
    precip_pct    INTEGER,
    weather_code  INTEGER,
    pressure      REAL,
    cloud_cover   INTEGER,
    wind_speed    REAL,
    humidity      INTEGER,
    UNIQUE(location_id, forecast_hour)
);
CREATE INDEX IF NOT EXISTS idx_wh_loc_hour
    ON weather_hourly(location_id, forecast_hour);

CREATE TABLE IF NOT EXISTS weather_daily (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    location_id   INTEGER NOT NULL REFERENCES weather_locations(id),
    fetched_at    TEXT    NOT NULL,
    forecast_date TEXT    NOT NULL,
    temp_max      REAL,
    temp_min      REAL,
    precip_pct_max INTEGER,
    weather_code  INTEGER,
    pressure_mean REAL,
    wind_max      REAL,
    UNIQUE(location_id, forecast_date)
);
CREATE INDEX IF NOT EXISTS idx_wd_loc_date
    ON weather_daily(location_id, forecast_date);
"""


class WeatherDB:
    """SQLite 기반 날씨 데이터 저장소."""

    def __init__(self, db_path: Path | str = _DEFAULT_DB):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(DDL)

    # ── 지점 관리 ──────────────────────────────────────

    def upsert_location(self, city: str, lat: float, lon: float) -> int:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO weather_locations(city, lat, lon)
                   VALUES(?,?,?)
                   ON CONFLICT(city) DO UPDATE SET lat=excluded.lat, lon=excluded.lon""",
                (city, lat, lon),
            )
            row = conn.execute(
                "SELECT id FROM weather_locations WHERE city=?", (city,)
            ).fetchone()
            return row["id"]

    def get_location_id(self, city: str) -> int | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM weather_locations WHERE city=?", (city,)
            ).fetchone()
            return row["id"] if row else None

    # ── 현재 날씨 저장 ──────────────────────────────────

    def save_current(self, loc_id: int, w: dict) -> None:
        now = datetime.now().strftime("%Y-%m-%dT%H:%M")
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO weather_current
                   (location_id, observed_at, temp, feels_like, humidity,
                    pressure, pressure_trend, pressure_delta3h,
                    wind_speed, wind_dir, cloud_cover, precip_now,
                    weather_code, condition, dew_point_spread,
                    next6h_precip, next24h_precip)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    loc_id, now,
                    w.get("temp"), w.get("feels_like"), w.get("humidity"),
                    w.get("pressure"), w.get("pressure_trend"),
                    w.get("pressure_delta3h"), w.get("wind_speed"),
                    w.get("wind_dir"), w.get("cloud_cover"), w.get("precip_now"),
                    w.get("weather_code"), w.get("condition"),
                    w.get("dew_point_spread"), w.get("next6h_precip_max"),
                    w.get("next24h_precip_max"),
                ),
            )

    # ── 시간별 예보 저장 ────────────────────────────────

    def save_hourly(self, loc_id: int, hourly: list[dict], fetched_at: str) -> None:
        rows = [
            (
                loc_id, fetched_at, h.get("forecast_hour", h.get("hour")),
                h.get("temp"), h.get("precip_pct"), h.get("weather_code"),
                h.get("pressure"), h.get("cloud"), h.get("wind"), h.get("humidity"),
            )
            for h in hourly
        ]
        with self._connect() as conn:
            conn.executemany(
                """INSERT INTO weather_hourly
                   (location_id, fetched_at, forecast_hour, temp, precip_pct,
                    weather_code, pressure, cloud_cover, wind_speed, humidity)
                   VALUES(?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(location_id, forecast_hour)
                   DO UPDATE SET
                     temp=excluded.temp, precip_pct=excluded.precip_pct,
                     weather_code=excluded.weather_code, pressure=excluded.pressure,
                     cloud_cover=excluded.cloud_cover, wind_speed=excluded.wind_speed,
                     humidity=excluded.humidity, fetched_at=excluded.fetched_at""",
                rows,
            )

    # ── 일별 예보 저장 ──────────────────────────────────

    def save_daily(self, loc_id: int, daily: list[dict], fetched_at: str) -> None:
        rows = [
            (
                loc_id, fetched_at, d["date"],
                d.get("temp_max"), d.get("temp_min"), d.get("precip_pct"),
                d.get("weather_code"), d.get("pressure"), None,
            )
            for d in daily
        ]
        with self._connect() as conn:
            conn.executemany(
                """INSERT INTO weather_daily
                   (location_id, fetched_at, forecast_date, temp_max, temp_min,
                    precip_pct_max, weather_code, pressure_mean, wind_max)
                   VALUES(?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(location_id, forecast_date)
                   DO UPDATE SET
                     temp_max=excluded.temp_max, temp_min=excluded.temp_min,
                     precip_pct_max=excluded.precip_pct_max,
                     weather_code=excluded.weather_code,
                     pressure_mean=excluded.pressure_mean,
                     fetched_at=excluded.fetched_at""",
                rows,
            )

    # ── 조회 ────────────────────────────────────────────

    def load_current_history(self, city: str, hours: int = 48) -> list[dict]:
        loc_id = self.get_location_id(city)
        if loc_id is None:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM weather_current
                   WHERE location_id=?
                   ORDER BY observed_at DESC LIMIT ?""",
                (loc_id, hours),
            ).fetchall()
        return [dict(r) for r in rows]

    def load_daily_history(self, city: str, days: int = 7) -> list[dict]:
        loc_id = self.get_location_id(city)
        if loc_id is None:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM weather_daily
                   WHERE location_id=?
                   ORDER BY forecast_date LIMIT ?""",
                (loc_id, days),
            ).fetchall()
        return [dict(r) for r in rows]
