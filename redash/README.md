# Redash 설정 가이드

## 빠른 시작

```bash
# 1. Redash 실행
docker compose -f redash/docker-compose.yml up -d

# 2. DB 초기화 (최초 1회)
docker exec discovery_redash python manage.py database create_tables

# 3. 관리자 계정 생성
docker exec -it discovery_redash python manage.py users create_root \
  --email admin@discovery.com --password your_password --name "Discovery Admin"

# 4. 접속
open http://localhost:5000
```

## 데이터 소스 등록 (Redash UI)

### PostgreSQL (Discovery DB)
- **Type**: PostgreSQL
- **Host**: postgres (또는 localhost)
- **Port**: 5432
- **Database**: discovery
- **User**: discovery_user
- **Password**: discovery_pass

### SQLite (로컬 개발용)
Redash는 SQLite를 직접 지원하지 않습니다.
대신 **Python** 데이터 소스로 등록하거나, PostgreSQL로 데이터를 마이그레이션하세요.

## 준비된 쿼리 목록

| 파일 | 설명 | 파라미터 |
|------|------|---------|
| `01_voc_daily_stats.sql` | VOC 일별 통계 + RDI | start_date, end_date |
| `02_news_sentiment_trend.sql` | 뉴스 감성 트렌드 | days, category, ticker |
| `03_stock_signals.sql` | 주가 신호 분석 | hours, signal_type |
| `04_issue_alerts_dashboard.sql` | 통합 이슈 알림 | severity, alert_type, days |
| `05_keyword_frequency.sql` | 키워드 빈도 분석 | days, source_type |

## 추천 Redash 대시보드 구성

```
Discovery E-Commerce Dashboard
├── Row 1: VOC 스파이크 현황 (쿼리 01)
│   ├── Bar Chart: 일별 RDI 점수
│   └── Counter: 현재 RDI / 스파이크 횟수
├── Row 2: 뉴스 감성 트렌드 (쿼리 02)
│   ├── Stacked Bar: 일별 긍정/부정/중립
│   └── Line: 평균 Impact Score
├── Row 3: 주가 신호 (쿼리 03)
│   └── Table: 종목별 신호 (클릭 → 관련 뉴스)
└── Row 4: 이슈 알림 (쿼리 04)
    └── Table: 알림 목록 (심각도 색상 표시)
```

## 데이터 연동

### SQLite → PostgreSQL 마이그레이션
```bash
# Python으로 SQLite 데이터를 PostgreSQL로 복사
python scripts/migrate_sqlite_to_pg.py
```

### 기존 프로젝트 데이터 연동
- Purple-Letter DB: `C:\Discovery\Land\Purple-Letter\data\`
- e-commerce-discovery DB: `C:\Discovery\Ocean\e-commerce-discovery\db\`
- k_rdi_backtest CSV: `C:\Discovery\Land\k_rdi_backtest\data\processed\`

환경변수(.env)에 경로 설정 후 `python scripts/import_legacy_data.py` 실행
