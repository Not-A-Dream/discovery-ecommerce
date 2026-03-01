# Discovery E-Commerce Intelligence

> 뉴스·VOC·주가 통합 기반 이커머스 이슈 스파이크 탐지 시스템

---

## 개요

Discovery E-Commerce Intelligence는 뉴스 감성분석, VOC(고객 리뷰) 이상감지, 주가 신호, 실시간 기상 데이터를 통합하여 단일 분석 대시보드로 제공하는 다중 신호 모니터링 시스템입니다. 이커머스 이슈가 확대되기 전 조기 경고 신호를 포착하는 것을 목표로 합니다.

---

## 아키텍처

```
Discovery E-Commerce Intelligence
|
+-- news-administor        뉴스 수집·스코어링·메모 관리 허브
|   +-- Purple-Letter 엔진 (ImpactScore, 감성분석)
|
+-- signal-stock           이커머스 주가 신호 모니터링
|   +-- e-commerce-discovery 엔진 (yfinance, NewsAPI)
|
+-- voc-spike              고객 리뷰 이상감지 (RDI 모델)
|   +-- k_rdi_backtest 모델 (ROC-AUC 0.94)
|
+-- Redash                 SQL 기반 데이터 쿼리 대시보드  [우선순위 1순위]
|   +-- 5개 사전 구성 쿼리 + 통합 이슈 알림 조회
|
+-- Streamlit              통합 대시보드 + 기상캐스터 뉴스
    +-- 감성 게이지 + 타임라인 + 클릭 연계 + 날씨 캐스터
```

---

## 저장소 구조

```
discovery-ecommerce/
|-- streamlit/
|   |-- app.py                       메인 대시보드 진입점
|   |-- requirements.txt
|   |-- pages/
|   |   +-- 0_Weather_News.py        기상캐스터 뉴스 페이지 (shadcn UI)
|   |-- weather/
|   |   |-- weather_service.py       Open-Meteo API 클라이언트 + WeatherKit 설계 참조
|   |   |-- weather_db.py            SQLite 날씨 데이터 저장소 (4개 테이블)
|   |   +-- caster_engine.py         규칙 기반 한국어 기상 브리핑 엔진
|   |-- components/
|   |   +-- weather_card.py          날씨 카드 컴포넌트 (예비)
|   +-- data/
|-- redash/
|   +-- queries/                     사전 구성 SQL 쿼리 파일
|-- db/
|   +-- discovery.db                 SQLite 데이터베이스 (개발 환경)
|-- .env.example
|-- Makefile
+-- docker-compose.yml
```

---

## 빠른 시작

### 1. Streamlit만 실행 (즉시 확인)

```bash
cd C:\Discovery\Cosmo\dev\discovery-ecommerce
make streamlit
# 또는 직접 실행:
cd streamlit && pip install -r requirements.txt && streamlit run app.py
```

접속 주소: http://localhost:8501

### 2. Redash 실행 (Docker 필요)

```bash
make redash
# 약 30초 후 http://localhost:5000 접속

# 최초 1회 DB 초기화:
docker exec discovery_redash python manage.py database create_tables
docker exec -it discovery_redash python manage.py users create_root \
  --email admin@discovery.com --password yourpass --name Admin
```

### 3. 전체 스택 실행

```bash
cp .env.example .env    # API 키 설정
make all
```

---

## 서비스 접속 주소

| 서비스           | URL                          | 설명                     |
|------------------|------------------------------|--------------------------|
| Streamlit        | http://localhost:8501        | 메인 대시보드             |
| Redash           | http://localhost:5000        | SQL 쿼리 분석             |
| News Admin API   | http://localhost:8000/docs   | 뉴스 관리 REST API        |
| Signal Stock API | http://localhost:8001/docs   | 주가 신호 REST API        |
| VOC Spike API    | http://localhost:8002/docs   | VOC 이상감지 REST API     |

---

## Weather News 모듈

Weather News 페이지(`pages/0_Weather_News.py`)는 국내 4개 도시에 대한 기상캐스터형 브리핑을 제공합니다. Open-Meteo 무료 API를 데이터 소스로 사용하며, Apple WeatherKit REST API 명세를 설계 레퍼런스로 참조합니다.

### 주요 기능

- Open-Meteo 실시간 날씨 데이터 (API 키 불필요)
- 규칙 기반 한국어 캐스터 엔진 — 구조화된 기상 브리핑 생성
- 기상 정량 지표: 기압 추세, 이슬점 스프레드, 강수확률
- 24시간 기온·강수확률·기압 추이 차트 (Plotly)
- 7일 예보 — 기온 범위 시각화 포함
- shadcn/ui 메트릭 카드 8개 (도시별 핵심 지표)
- 도시 탭: 서울, 부산, 제주, 대구
- WeatherKit REST API 연동 설계 참고 문서 (JWT/ES256 인증)

### 날씨 데이터 파이프라인

```
스케줄러 (5분) --> fetch_weather() --> WeatherDB.save_current()
                                   --> WeatherDB.save_hourly()
                                   --> Streamlit 캐시 (TTL=300s)
```

### 캐스터 엔진 로직

`caster_engine.py`는 규칙 기반 로직으로 한국어 기상 브리핑을 생성합니다:

| 신호                      | 임계값                       | 출력                          |
|---------------------------|------------------------------|-------------------------------|
| 강수확률                  | 6h 내 >= 60%                 | 우산 필수 권고                |
| 기압 추세 (급하강)        | delta <= -3.0 hPa/3h         | 날씨 변화 경고                |
| 이슬점 스프레드           | <= 3.0 도씨                  | 대기 포화 경고                |
| WMO 코드 (뇌우)           | 95, 96, 99                   | 낙뢰 위험 권고                |
| WMO 코드 (눈)             | 71, 73, 75, 77               | 도로 결빙 주의                |
| 기온                      | >= 30 도씨 / <= 3 도씨       | 폭염 / 한파 주의              |
| 일교차                    | >= 12 도씨                   | 레이어링 권장                 |
| 풍속                      | >= 30 km/h                   | 강풍 주의                     |

신뢰도 점수는 불확실성 요인에 따른 패널티 누적 모델로 0~100 범위로 산출됩니다.

### WeatherKit 연동 설계 참고

Open-Meteo에서 Apple WeatherKit REST API로 전환 시:

```
엔드포인트:
  GET https://weatherkit.apple.com/api/v1/weather/{lang}/{lat}/{lon}
      ?dataSets=currentWeather,forecastHourly,forecastDaily
      &timezone=Asia/Seoul

인증:
  Apple Developer 자격증명으로 ES256 서명된 JWT
  Headers: { kid: KEY_ID, id: TEAM_ID.BUNDLE_ID }
  Claims:  { iss: TEAM_ID, sub: BUNDLE_ID, exp: now+1800 }

주의:
  forecastNextHour (분 단위 강수 nowcast)는 한국 미지원.
  대안: 기상청 동네예보 API (sub-hourly 강수 데이터 제공).
```

### 날씨 DB 스키마

SQLite(개발 환경) / PostgreSQL(운영 환경):

```
weather_locations    -- 관측 지점 목록
weather_current      -- 현재 날씨 스냅샷 (5분마다 upsert)
weather_hourly       -- 시간별 예보 (1시간마다 덮어쓰기)
weather_daily        -- 일별 예보 (1일마다 덮어쓰기)
```

PostgreSQL 전환 시: `weather_current`는 TimescaleDB hypertable로 변환 가능합니다.
`SELECT create_hypertable('weather_current', 'observed_at');`

---

## 데이터 흐름

```
[뉴스 RSS/API]   --> news-administor  --> DB(news_articles)
                                       |
[yfinance]       --> signal-stock     --> DB(stock_signals)   --> issue_alerts
                                       |                            |
[리뷰 CSV]       --> voc-spike        --> DB(voc_daily_stats)       |
                                                                    |
                     Redash <-- PostgreSQL <------------------------+
                     Streamlit <-- SQLite (개발) / PostgreSQL (운영)

[Open-Meteo API] --> weather_service --> DB(weather_current / hourly / daily)
                                     --> Streamlit Weather News 페이지
```

---

## 기존 프로젝트 연동

| 기존 프로젝트          | 새 모듈          | 활용 방식                                             |
|------------------------|------------------|-------------------------------------------------------|
| Purple-Letter          | news-administor  | ImpactScorer 및 transformer 파이프라인 직접 import    |
| e-commerce-discovery   | signal-stock     | collector/price.py, notion/writer.py 재사용           |
| k_rdi_backtest         | voc-spike        | 학습된 모델(model.pkl) + rdi_data.csv 재사용          |

---

## 환경변수

`.env.example`을 `.env`로 복사 후 설정:

```bash
NEWSAPI_KEY=...            # https://newsapi.org 무료 가입
NOTION_TOKEN=...           # 기존 e-commerce-discovery 설정값 재사용
TELEGRAM_BOT_TOKEN=...     # 기존 e-commerce-discovery 설정값 재사용
REDASH_SECRET_KEY=...      # 임의의 긴 문자열
```

---

## 대시보드 구성

- **게이지**: 전체 감성 점수 (1~5, 긍정/중립/부정)
- **도넛 차트**: 긍정·부정·중립 비율 분해
- **KPI 카드**: 수집 뉴스 수, VOC 리뷰 수, HIGH 알림 수
- **타임라인**: 일별 스택 바 (긍/부/중) + 감성점수 라인 + VOC 스파이크 마킹
- **사이드바 알림**: 클릭 시 관련 뉴스 + 담당자 코멘트 패널 확장
- **Weather News**: 기상캐스터 브리핑 + 8개 메트릭 카드 + 24시간 차트 + 7일 예보

---

## Redash 쿼리 목록

| No. | 파일                         | 용도                                          |
|-----|------------------------------|-----------------------------------------------|
| 01  | voc_daily_stats.sql          | VOC 일별 통계 + RDI 이동평균                  |
| 02  | news_sentiment_trend.sql     | 뉴스 감성 + Impact 점수 트렌드                |
| 03  | stock_signals.sql            | 주가 신호 + 관련 뉴스 연계                    |
| 04  | issue_alerts_dashboard.sql   | 통합 이슈 알림 (클릭 시 뉴스 연동)           |
| 05  | keyword_frequency.sql        | 뉴스+VOC 통합 키워드 빈도                     |

---

## 배포 (Streamlit Cloud)

```bash
# 1. GitHub에 코드 푸시
git init && git add . && git commit -m "feat: discovery ecommerce v0.1"
git remote add origin https://github.com/your-id/discovery-ecommerce.git
git push -u origin main

# 2. https://share.streamlit.io 접속
# 3. New app -> GitHub 연결 -> streamlit/app.py 선택
# 4. 환경변수(secrets) 설정 후 Deploy
```

Streamlit Cloud 무료 플랜으로 충분합니다 (공개 저장소 기준).

---

## 기술 스택

| 레이어           | 기술                                                    |
|------------------|---------------------------------------------------------|
| 대시보드         | Streamlit 1.32+, streamlit-shadcn-ui, streamlit-lottie  |
| 차트             | Plotly 5.19+                                            |
| 날씨 API         | Open-Meteo (무료), WeatherKit (설계 레퍼런스)           |
| 주가 데이터      | yfinance                                                |
| 뉴스 데이터      | NewsAPI                                                 |
| 데이터베이스(개발)| SQLite (WAL 저널 모드)                                 |
| 데이터베이스(운영)| PostgreSQL + TimescaleDB (선택)                        |
| 분석 UI          | Redash                                                  |
| ML 모델          | scikit-learn (RDI 이상감지, ROC-AUC 0.94)              |
| 컨테이너화       | Docker Compose                                          |

---

## 라이선스

이 프로젝트는 **Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)** 라이선스를 따릅니다.

비상업적 목적이라면 출처를 밝히는 조건으로 자유롭게 공유하고 수정할 수 있습니다.
**어떠한 형태의 상업적 사용도 허용되지 않습니다.**

라이선스 전문: [LICENSE](./LICENSE)
한국어 요약 참고: https://creativecommons.org/licenses/by-nc/4.0/deed.ko
