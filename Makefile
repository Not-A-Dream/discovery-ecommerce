# ============================================================
# Discovery E-Commerce Intelligence — 편의 명령어
# ============================================================

.PHONY: help streamlit redash all stop clean db-init

help:
	@echo ""
	@echo "  Discovery E-Commerce Intelligence"
	@echo "  =================================="
	@echo ""
	@echo "  make streamlit   -- Streamlit 대시보드만 실행 (로컬, 포트 8501)"
	@echo "  make redash      -- Redash만 실행 (Docker, 포트 5000)"
	@echo "  make all         -- 전체 스택 실행 (Docker Compose)"
	@echo "  make stop        -- 전체 중지"
	@echo "  make db-init     -- SQLite DB 초기화"
	@echo "  make install     -- Streamlit 의존성 설치"
	@echo ""

# ── Streamlit 로컬 실행 (가장 빠른 시작) ──────────────────
streamlit: install
	cd streamlit && streamlit run app.py

install:
	cd streamlit && pip install -r requirements.txt

# ── DB 초기화 ──────────────────────────────────────────────
db-init:
	python -c "import sys; sys.path.insert(0,'db'); from manager import init_db; init_db()"

# ── Redash만 실행 ──────────────────────────────────────────
redash:
	docker compose up -d postgres redis redash redash-worker redash-scheduler
	@echo ""
	@echo "  Redash 시작 중... (약 30초 소요)"
	@echo "  접속: http://localhost:5000"
	@echo ""
	@echo "  초기 설정 (최초 1회):"
	@echo "    docker exec discovery_redash python manage.py database create_tables"
	@echo "    docker exec -it discovery_redash python manage.py users create_root \\"
	@echo "      --email admin@discovery.com --password yourpass --name Admin"
	@echo ""

# ── 전체 스택 ──────────────────────────────────────────────
all:
	docker compose up -d
	@echo ""
	@echo "  서비스 접속 주소:"
	@echo "    Streamlit:  http://localhost:8501"
	@echo "    Redash:     http://localhost:5000"
	@echo "    News API:   http://localhost:8000/docs"
	@echo "    Stock API:  http://localhost:8001/docs"
	@echo "    VOC API:    http://localhost:8002/docs"
	@echo ""

stop:
	docker compose down

clean:
	docker compose down -v
	find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true

# ── 백엔드만 개별 실행 ─────────────────────────────────────
news-admin:
	cd news-administor && pip install -r requirements.txt -q && \
	python -m uvicorn app.main:app --reload --port 8000

signal-stock:
	cd signal-stock && pip install -r requirements.txt -q && \
	python -m uvicorn main:app --reload --port 8001

voc-spike:
	cd voc-spike && pip install -r requirements.txt -q && \
	python -m uvicorn api.main:app --reload --port 8002
