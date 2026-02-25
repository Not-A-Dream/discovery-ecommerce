# Discovery E-Commerce Intelligence

> 이커머스 이슈 스파이크 탐지 시스템 — 뉴스·VOC·주가 통합 분석

## 시스템 구조

```
Discovery E-Commerce Intelligence
│
├── 📰 news-administor     뉴스 수집·스코어링·메모 관리 허브
│   └── Purple-Letter 엔진 (ImpactScore, 감성분석) 재사용
│
├── 📈 signal-stock        이커머스 주가 신호 모니터링
│   └── e-commerce-discovery 엔진 (yfinance, NewsAPI) 재사용
│
├── 🔔 voc-spike           고객 리뷰 이상감지 (RDI 모델)
│   └── k_rdi_backtest 모델 (ROC-AUC 0.94) 재사용
│
├── 📊 Redash              SQL 기반 데이터 쿼리 대시보드 ← 우선순위 1순위
│   └── 5개 준비된 쿼리 + 통합 이슈 알림 조회
│
└── 🖥️ Streamlit           통합 대시보드 (무료 배포)
    └── 감성 게이지 + 타임라인 + 클릭 → 뉴스 연계
```

## 빠른 시작

### 1. Streamlit만 실행 (즉시 확인 가능)

```bash
cd C:\Discovery\Cosmo\dev\discovery-ecommerce
make streamlit
# 또는
cd streamlit && pip install -r requirements.txt && streamlit run app.py
```

→ http://localhost:8501 접속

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

## 서비스 접속 주소

| 서비스 | URL | 설명 |
|--------|-----|------|
| Streamlit | http://localhost:8501 | 메인 대시보드 |
| Redash | http://localhost:5000 | SQL 쿼리 분석 |
| News Admin API | http://localhost:8000/docs | 뉴스 관리 API |
| Signal Stock API | http://localhost:8001/docs | 주가 신호 API |
| VOC Spike API | http://localhost:8002/docs | VOC 이상감지 API |

## Streamlit 무료 배포 (Streamlit Cloud)

```bash
# 1. GitHub에 코드 푸시
git init && git add . && git commit -m "feat: discovery ecommerce v0.1"
git remote add origin https://github.com/your-id/discovery-ecommerce.git
git push -u origin main

# 2. https://share.streamlit.io 접속
# 3. "New app" → GitHub 연결 → streamlit/app.py 선택
# 4. 환경변수(secrets) 설정 후 Deploy
```

> **비용**: Streamlit Cloud 무료 플랜으로 충분 (공개 repo)

## 데이터 흐름

```
[뉴스 RSS/API]  →  news-administor  →  DB(news_articles)
                                    ↓
[yfinance]      →  signal-stock    →  DB(stock_signals)    →  issue_alerts
                                    ↓                               ↓
[리뷰 CSV]      →  voc-spike       →  DB(voc_daily_stats)          ↓
                                                                    ↓
                    Redash ←── PostgreSQL ←──────────────────────────┘
                    Streamlit ←── SQLite (개발) / PostgreSQL (운영)
```

## 기존 프로젝트 연동

| 기존 프로젝트 | 새 모듈 | 활용 방식 |
|-------------|---------|----------|
| Purple-Letter | news-administor | ImpactScorer, transformer 직접 import |
| e-commerce-discovery | signal-stock | collector/price.py, notion/writer.py 재사용 |
| k_rdi_backtest | voc-spike | 학습된 모델(model.pkl) + rdi_data.csv 재사용 |

## 환경변수

`.env.example`을 `.env`로 복사 후 설정:

```bash
NEWSAPI_KEY=...           # https://newsapi.org 무료 가입
NOTION_TOKEN=...          # 기존 e-commerce-discovery 설정값 재사용
TELEGRAM_BOT_TOKEN=...    # 기존 e-commerce-discovery 설정값 재사용
REDASH_SECRET_KEY=...     # 임의의 긴 문자열
```

## 대시보드 구성 (이미지 레퍼런스)

- **게이지**: 전체 감성 점수 (1~5, Positive/Neutral/Negative)
- **도넛 차트**: 긍정/부정/중립 비율
- **KPI 카드**: 수집 뉴스 수, VOC 리뷰 수, HIGH 알림 수
- **타임라인**: 일별 스택 바 (긍/부/중) + 감성점수 라인 + VOC 스파이크 마킹
- **사이드바 알림**: 클릭 → 관련 뉴스 + 담당자 코멘트 패널

## Redash 쿼리 목록

| # | 파일 | 용도 |
|---|------|------|
| 01 | voc_daily_stats.sql | VOC 일별 통계 + RDI 이동평균 |
| 02 | news_sentiment_trend.sql | 뉴스 감성 + Impact 트렌드 |
| 03 | stock_signals.sql | 주가 신호 + 관련 뉴스 연계 |
| 04 | issue_alerts_dashboard.sql | 통합 이슈 알림 (클릭 → 뉴스) |
| 05 | keyword_frequency.sql | 뉴스+VOC 통합 키워드 빈도 |
