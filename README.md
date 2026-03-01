# Discovery E-Commerce Intelligence

※ 한글은 README_KO.md파일 참고

> Integrated e-commerce intelligence platform for detecting issue spikes across news, customer reviews, and stock signals.

---

## Overview

Discovery E-Commerce Intelligence is a multi-signal monitoring system that aggregates news sentiment, VOC (Voice of Customer) anomaly detection, stock price signals, and real-time weather data into a unified analytical dashboard. It is designed to surface early warning signals before e-commerce issues escalate.

---

## Architecture

```
Discovery E-Commerce Intelligence
|
+-- news-administor        News ingestion, scoring, and memo management
|   +-- Purple-Letter engine (ImpactScore, sentiment analysis)
|
+-- signal-stock           E-commerce stock signal monitoring
|   +-- e-commerce-discovery engine (yfinance, NewsAPI)
|
+-- voc-spike              Customer review anomaly detection (RDI model)
|   +-- k_rdi_backtest model (ROC-AUC 0.94)
|
+-- Redash                 SQL-based query dashboard  [Priority 1]
|   +-- 5 pre-built queries + integrated issue alert view
|
+-- Streamlit              Unified dashboard with Weather News
    +-- Sentiment gauge + timeline + click-to-news + weather caster
```

---

## Repository Structure

```
discovery-ecommerce/
|-- streamlit/
|   |-- app.py                       Main dashboard entry point
|   |-- requirements.txt
|   |-- pages/
|   |   +-- 0_Weather_News.py        Weather caster news page (shadcn UI)
|   |-- weather/
|   |   |-- weather_service.py       Open-Meteo API client + WeatherKit reference
|   |   |-- weather_db.py            SQLite weather data store (4 tables)
|   |   +-- caster_engine.py         Rule-based Korean meteorological briefing engine
|   |-- components/
|   |   +-- weather_card.py          Weather card component (reserved)
|   +-- data/
|-- redash/
|   +-- queries/                     Pre-built SQL query files
|-- db/
|   +-- discovery.db                 SQLite database (development)
|-- .env.example
|-- Makefile
+-- docker-compose.yml
```

---

## Quick Start

### 1. Streamlit only (immediate preview)

```bash
cd C:\Discovery\Cosmo\dev\discovery-ecommerce
make streamlit
# or manually:
cd streamlit && pip install -r requirements.txt && streamlit run app.py
```

Access at: http://localhost:8501

### 2. Redash (requires Docker)

```bash
make redash
# After ~30 seconds, access at: http://localhost:5000

# First-time setup (run once):
docker exec discovery_redash python manage.py database create_tables
docker exec -it discovery_redash python manage.py users create_root \
  --email admin@discovery.com --password yourpass --name Admin
```

### 3. Full stack

```bash
cp .env.example .env    # configure API keys
make all
```

---

## Service Endpoints

| Service           | URL                          | Description                   |
|-------------------|------------------------------|-------------------------------|
| Streamlit         | http://localhost:8501        | Main dashboard                |
| Redash            | http://localhost:5000        | SQL query analytics           |
| News Admin API    | http://localhost:8000/docs   | News management REST API      |
| Signal Stock API  | http://localhost:8001/docs   | Stock signal REST API         |
| VOC Spike API     | http://localhost:8002/docs   | VOC anomaly detection API     |

---

## Weather News Module

The Weather News page (`pages/0_Weather_News.py`) provides a meteorological caster-style briefing for four Korean cities, built on top of the Open-Meteo free API and designed against the Apple WeatherKit REST API specification.

### Key Features

- Real-time weather data via Open-Meteo (no API key required)
- Rule-based Korean caster engine generating structured briefings
- Quantified meteorological indicators: pressure trend, dew point spread, precipitation probability
- 24-hour temperature, precipitation, and pressure trend charts (Plotly)
- 7-day forecast with temperature range visualization
- shadcn/ui metric cards for 8 key weather indicators per city
- City tabs: Seoul, Busan, Jeju, Daegu
- WeatherKit REST API integration reference (JWT/ES256 authentication design)

### Weather Data Pipeline

```
Scheduler (5 min) --> fetch_weather() --> WeatherDB.save_current()
                                      --> WeatherDB.save_hourly()
                                      --> Streamlit cache (TTL=300s)
```

### Caster Engine Logic

The `caster_engine.py` module applies rule-based logic to produce Korean-language weather briefings:

| Signal                        | Threshold                  | Output                         |
|-------------------------------|----------------------------|--------------------------------|
| Precipitation probability     | >= 60% (6h)                | Umbrella advisory              |
| Pressure trend (fast fall)    | delta <= -3.0 hPa/3h       | Weather change warning         |
| Dew point spread              | <= 3.0 deg C               | Near-saturation warning        |
| WMO code (thunderstorm)       | 95, 96, 99                 | Lightning hazard advisory      |
| WMO code (snow)               | 71, 73, 75, 77             | Road icing advisory            |
| Temperature                   | >= 30 deg C or <= 3 deg C  | Heat wave / cold wave advisory |
| Daily temperature range       | >= 12 deg C                | Layering recommendation        |
| Wind speed                    | >= 30 km/h                 | Strong wind advisory           |

Confidence score is computed from a penalty accumulation model (0 to 100).

### WeatherKit Integration Reference

When migrating from Open-Meteo to Apple WeatherKit REST API:

```
Endpoint:
  GET https://weatherkit.apple.com/api/v1/weather/{lang}/{lat}/{lon}
      ?dataSets=currentWeather,forecastHourly,forecastDaily
      &timezone=Asia/Seoul

Authentication:
  JWT signed with ES256 using Apple Developer credentials
  Headers: { kid: KEY_ID, id: TEAM_ID.BUNDLE_ID }
  Claims:  { iss: TEAM_ID, sub: BUNDLE_ID, exp: now+1800 }

Note:
  forecastNextHour (minute-level nowcast) is not supported in South Korea.
  Use Korea Meteorological Administration (KMA) neighborhood forecast API
  as an alternative for sub-hourly precipitation data.
```

### Weather Database Schema

SQLite (development) / PostgreSQL (production):

```
weather_locations    -- observation site registry
weather_current      -- current weather snapshots (upsert every 5 min)
weather_hourly       -- hourly forecast (overwrite every hour)
weather_daily        -- daily forecast (overwrite daily)
```

PostgreSQL migration: `weather_current` can be converted to a TimescaleDB hypertable
using `SELECT create_hypertable('weather_current', 'observed_at')`.

---

## Data Flow

```
[News RSS/API]   --> news-administor  --> DB(news_articles)
                                      |
[yfinance]       --> signal-stock    --> DB(stock_signals)   --> issue_alerts
                                      |                             |
[Review CSV]     --> voc-spike       --> DB(voc_daily_stats)        |
                                                                    |
                     Redash <-- PostgreSQL <-----------------------+
                     Streamlit <-- SQLite (dev) / PostgreSQL (prod)

[Open-Meteo API] --> weather_service --> DB(weather_current / hourly / daily)
                                     --> Streamlit Weather News page
```

---

## Existing Project Integration

| Source Project         | Module           | Integration Method                                      |
|------------------------|------------------|---------------------------------------------------------|
| Purple-Letter          | news-administor  | Direct import of ImpactScorer and transformer pipeline  |
| e-commerce-discovery   | signal-stock     | Reuse collector/price.py and notion/writer.py           |
| k_rdi_backtest         | voc-spike        | Reuse trained model (model.pkl) and rdi_data.csv        |

---

## Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
NEWSAPI_KEY=...            # Free registration at https://newsapi.org
NOTION_TOKEN=...           # Reuse from existing e-commerce-discovery setup
TELEGRAM_BOT_TOKEN=...     # Reuse from existing e-commerce-discovery setup
REDASH_SECRET_KEY=...      # Any long random string
```

---

## Dashboard Composition

- **Gauge**: Overall sentiment score (1 to 5, Positive / Neutral / Negative)
- **Donut chart**: Positive / negative / neutral ratio breakdown
- **KPI cards**: Total news collected, VOC review count, HIGH alert count
- **Timeline**: Daily stacked bar (pos/neg/neu) + sentiment score line + VOC spike markers
- **Sidebar alerts**: Click to expand related news and analyst comment panel
- **Weather News**: Meteorological caster briefing with 8 metric cards, 24h chart, 7-day forecast

---

## Redash Query Reference

| No. | File                         | Purpose                                         |
|-----|------------------------------|-------------------------------------------------|
| 01  | voc_daily_stats.sql          | VOC daily statistics and RDI moving average     |
| 02  | news_sentiment_trend.sql     | News sentiment and impact score trend           |
| 03  | stock_signals.sql            | Stock signals linked to related news            |
| 04  | issue_alerts_dashboard.sql   | Integrated issue alerts with click-to-news      |
| 05  | keyword_frequency.sql        | Combined news and VOC keyword frequency         |

---

## Deployment (Streamlit Cloud)

```bash
# 1. Push to GitHub
git init && git add . && git commit -m "feat: discovery ecommerce v0.1"
git remote add origin https://github.com/your-id/discovery-ecommerce.git
git push -u origin main

# 2. Visit https://share.streamlit.io
# 3. New app -> connect GitHub -> select streamlit/app.py
# 4. Configure environment variables (secrets) and deploy
```

Streamlit Cloud free tier is sufficient for public repositories.

---

## Technology Stack

| Layer            | Technology                                           |
|------------------|------------------------------------------------------|
| Dashboard        | Streamlit 1.32+, streamlit-shadcn-ui, streamlit-lottie |
| Charts           | Plotly 5.19+                                         |
| Weather API      | Open-Meteo (free), WeatherKit (reference design)     |
| Stock data       | yfinance                                             |
| News data        | NewsAPI                                              |
| Database (dev)   | SQLite with WAL journal mode                         |
| Database (prod)  | PostgreSQL + TimescaleDB (optional)                  |
| Analytics UI     | Redash                                               |
| ML model         | scikit-learn (RDI anomaly detection, ROC-AUC 0.94)   |
| Containerization | Docker Compose                                       |

---

## License

This project is licensed under the
**Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)**.

You are free to share and adapt this work for any non-commercial purpose,
provided that you give appropriate credit and indicate if changes were made.
**Commercial use of any kind is not permitted.**

Full license text: [LICENSE](./LICENSE)
Human-readable summary: https://creativecommons.org/licenses/by-nc/4.0/
