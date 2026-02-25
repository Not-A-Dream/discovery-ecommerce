#!/usr/bin/env bash
# ============================================================
# Discovery E-Commerce Intelligence — run.sh
# make 대체 스크립트 (Git Bash / MINGW64 용)
# 사용법: bash run.sh [명령]
# ============================================================

set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

case "$1" in

  install)
    echo "[install] Streamlit 의존성 설치 중..."
    pip install -r "$ROOT/streamlit/requirements.txt"
    echo "[install] 완료"
    ;;

  streamlit)
    echo "[streamlit] 의존성 확인 중..."
    pip install -r "$ROOT/streamlit/requirements.txt" -q
    echo "[streamlit] 대시보드 실행: http://localhost:8501"
    cd "$ROOT/streamlit" && streamlit run app.py
    ;;

  db-init)
    echo "[db-init] SQLite DB 초기화..."
    python -c "
import sys; sys.path.insert(0,'$ROOT/db')
from manager import init_db
init_db('$ROOT/db/schema.sql')
"
    echo "[db-init] 완료: $ROOT/db/discovery.db"
    ;;

  redash)
    echo "[redash] PostgreSQL + Redis 기동 중..."
    cd "$ROOT" && docker compose up -d postgres redis
    echo "[redash] DB 준비 대기 (15초)..."
    sleep 15

    echo "[redash] Redash DB 초기화 (최초 1회)..."
    docker compose run --rm redash create_db || echo "[redash] DB 이미 초기화됨 — 스킵"

    echo "[redash] Redash 서비스 기동 중..."
    docker compose up -d redash redash-worker redash-scheduler

    echo ""
    echo "  ✅ Redash 시작 완료"
    echo "  접속: http://localhost:5000"
    echo "  최초 접속 시 /setup 에서 관리자 계정 생성"
    echo ""
    ;;

  all)
    echo "[all] 전체 스택 기동 중..."
    cd "$ROOT"

    echo "  ① DB 초기화..."
    docker compose up -d postgres redis
    sleep 15
    docker compose run --rm redash create_db || true

    echo "  ② 전체 서비스 기동..."
    docker compose up -d

    echo ""
    echo "  ✅ 전체 서비스 기동 완료"
    echo "  Streamlit : http://localhost:8501"
    echo "  Redash    : http://localhost:5000"
    echo "  News API  : http://localhost:8000/docs"
    echo "  Stock API : http://localhost:8001/docs"
    echo "  VOC API   : http://localhost:8002/docs"
    echo ""
    ;;

  stop)
    echo "[stop] 모든 컨테이너 중지..."
    cd "$ROOT" && docker compose down
    ;;

  news-admin)
    echo "[news-admin] News Admin API 실행: http://localhost:8000"
    pip install -r "$ROOT/news-administor/requirements.txt" -q
    cd "$ROOT/news-administor" && python -m uvicorn app.main:app --reload --port 8000
    ;;

  signal-stock)
    echo "[signal-stock] Signal Stock API 실행: http://localhost:8001"
    pip install -r "$ROOT/signal-stock/requirements.txt" -q
    cd "$ROOT/signal-stock" && python -m uvicorn main:app --reload --port 8001
    ;;

  voc-spike)
    echo "[voc-spike] VOC Spike API 실행: http://localhost:8002"
    pip install -r "$ROOT/voc-spike/requirements.txt" -q
    cd "$ROOT/voc-spike" && python -m uvicorn api.main:app --reload --port 8002
    ;;

  *)
    echo ""
    echo "  Discovery E-Commerce Intelligence — run.sh"
    echo "  =========================================="
    echo ""
    echo "  bash run.sh install       -- 의존성 설치"
    echo "  bash run.sh streamlit     -- Streamlit 대시보드 실행 (포트 8501)"
    echo "  bash run.sh db-init       -- SQLite DB 초기화"
    echo "  bash run.sh redash        -- Redash 실행 (Docker, 포트 5000)"
    echo "  bash run.sh all           -- 전체 스택 실행"
    echo "  bash run.sh stop          -- 전체 중지"
    echo "  bash run.sh news-admin    -- News Admin API (포트 8000)"
    echo "  bash run.sh signal-stock  -- Signal Stock API (포트 8001)"
    echo "  bash run.sh voc-spike     -- VOC Spike API (포트 8002)"
    echo ""
    ;;
esac
