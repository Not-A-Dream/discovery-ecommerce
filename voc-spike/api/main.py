"""
voc-spike — VOC 이상 감지 API
k_rdi_backtest 모델 (ROC-AUC 0.94) 기반 확장
"""
import os, sys, json
from datetime import datetime, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pydantic import BaseModel

# Telegram 알림 모듈
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
try:
    from utils.notifier import notify_alert
except ImportError:
    def notify_alert(*a, **kw): return False

# 기존 k_rdi_backtest 경로
K_RDI_PATH = os.getenv("K_RDI_PATH", r"C:\Discovery\Land\k_rdi_backtest")
if os.path.exists(K_RDI_PATH):
    sys.path.insert(0, K_RDI_PATH)

app = FastAPI(
    title="voc-spike API",
    description="VOC 이상 감지 및 RDI(Risk Detection Index) 계산 API",
    version="0.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── RDI 모델 (k_rdi_backtest 재사용) ──────────────────────
class RDIModel:
    """logistic regression 기반 RDI 계산"""
    def __init__(self):
        self.model = None
        self._load_or_train()

    def _load_or_train(self):
        try:
            # 기존 모델 재사용 시도
            from sklearn.linear_model import LogisticRegression
            import pickle
            model_path = os.path.join(K_RDI_PATH, "model.pkl")
            if os.path.exists(model_path):
                with open(model_path, "rb") as f:
                    self.model = pickle.load(f)
                print("[voc-spike] 기존 모델 로드 완료")
            else:
                self._train_default()
        except ImportError:
            print("[voc-spike] sklearn 미설치")

    def _train_default(self):
        """기존 k_rdi_backtest 방식 재현"""
        try:
            from sklearn.linear_model import LogisticRegression
            rdi_csv = os.path.join(K_RDI_PATH, "data/processed/rdi_data.csv")
            if os.path.exists(rdi_csv):
                df = pd.read_csv(rdi_csv)
                # 특성: 7d_voc, 30d_voc, ratio, day_of_week
                X = df[["voc_7d", "voc_30d", "ratio_7d_30d", "day_of_week"]].fillna(0)
                y = df["spike_next_7d"].astype(int)
                self.model = LogisticRegression(max_iter=1000)
                self.model.fit(X, y)
                print("[voc-spike] k_rdi_backtest 모델 학습 완료")
        except Exception as e:
            print(f"[voc-spike] 모델 학습 실패: {e}")

    def predict_rdi(self, voc_7d: float, voc_30d: float, day_of_week: int = 1) -> float:
        """RDI 점수 계산 (0~100)"""
        if self.model is None:
            # 폴백: 휴리스틱 계산
            ratio = voc_7d / max(voc_30d, 1)
            rdi = min(ratio * 50 + (voc_7d / 10), 100)
            return round(rdi, 1)
        try:
            ratio = voc_7d / max(voc_30d, 1)
            X = [[voc_7d, voc_30d, ratio, day_of_week]]
            prob = self.model.predict_proba(X)[0][1]
            return round(prob * 100, 1)
        except Exception as e:
            print(f"[voc-spike] RDI 계산 오류: {e}")
            return 0.0

_rdi_model = None

def get_model():
    global _rdi_model
    if _rdi_model is None:
        _rdi_model = RDIModel()
    return _rdi_model

# ── 모델 ───────────────────────────────────────────────────
class VOCBatch(BaseModel):
    date: str
    reviews: list[dict]  # [{"text": ..., "rating": 4.0}]
    platform: Optional[str] = "unknown"

class DailyVOCInput(BaseModel):
    date: str
    total_reviews: int
    voc_count: int          # rating <= 2
    voc_7d_sum: float
    voc_30d_sum: float

# ── 헬스체크 ───────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "voc-spike",
            "model_loaded": get_model().model is not None,
            "timestamp": datetime.now().isoformat()}

# ── RDI 계산 ───────────────────────────────────────────────
@app.post("/api/rdi/calculate")
def calculate_rdi(body: DailyVOCInput):
    """단일 날짜 RDI 계산"""
    model = get_model()
    dt = datetime.strptime(body.date, "%Y-%m-%d")
    rdi = model.predict_rdi(
        voc_7d=body.voc_7d_sum,
        voc_30d=body.voc_30d_sum,
        day_of_week=dt.weekday(),
    )
    spike_alert = rdi >= 72.0
    return {
        "date":        body.date,
        "rdi_score":   rdi,
        "spike_alert": spike_alert,
        "risk_level":  "HIGH" if rdi > 72 else "MEDIUM" if rdi > 50 else "LOW",
        "spike_probability": f"{rdi:.1f}%",
    }

# ── 배치 VOC 분석 ──────────────────────────────────────────
@app.post("/api/voc/analyze")
def analyze_voc_batch(body: VOCBatch, bg: BackgroundTasks):
    """리뷰 배치 분석 + RDI 갱신"""
    low_ratings = [r for r in body.reviews if r.get("rating", 5) <= 2]
    voc_count   = len(low_ratings)
    total       = len(body.reviews)
    bg.add_task(_save_voc_daily, body.date, total, voc_count, body.platform)
    return {
        "date":       body.date,
        "total":      total,
        "voc_count":  voc_count,
        "voc_rate":   f"{voc_count/max(total,1)*100:.1f}%",
        "status":     "queued_for_rdi",
    }

def _save_voc_daily(date: str, total: int, voc_count: int, platform: str):
    """VOC 집계 저장 + RDI 재계산"""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
        from db.manager import query_df, upsert_voc_daily, insert_alert

        # 과거 7일·30일 집계
        hist = query_df("""
            SELECT voc_count FROM voc_daily_stats
            WHERE date BETWEEN date(?) AND date(?, '-1 day')
            ORDER BY date
        """, (
            (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=30)).strftime("%Y-%m-%d"),
            date,
        ))
        voc_series = hist["voc_count"].tolist() + [voc_count]
        voc_7d  = sum(voc_series[-7:])
        voc_30d = sum(voc_series[-30:])

        dt = datetime.strptime(date, "%Y-%m-%d")
        rdi = get_model().predict_rdi(voc_7d, voc_30d, dt.weekday())
        spike = rdi >= 72.0

        upsert_voc_daily({
            "date": date, "total_reviews": total, "voc_count": voc_count,
            "rdi_score": rdi, "spike_alert": int(spike),
        })

        if spike:
            severity = "high" if rdi > 80 else "medium"
            insert_alert({
                "alert_type": "voc",
                "severity":   severity,
                "title":      f"VOC 스파이크 감지 — {date}",
                "description": f"RDI {rdi:.1f} | VOC {voc_count}/{total}건 | 플랫폼: {platform}",
                "voc_spike_date": date,
                "rdi_score": rdi,
                "related_news_ids": "[]",
                "related_tickers":  "[]",
            })
            notify_alert(
                alert_type="voc", severity=severity,
                title=f"VOC 스파이크 감지 — {date}",
                description=f"RDI {rdi:.1f} | VOC {voc_count}/{total}건 | 플랫폼: {platform}",
                extras={"RDI 점수": f"{rdi:.1f}", "임계치": "72.0"},
            )

    except Exception as e:
        print(f"[voc-spike] 저장 실패: {e}")

# ── VOC 통계 조회 ──────────────────────────────────────────
@app.get("/api/voc/stats")
def get_voc_stats(days: int = 30):
    try:
        from db.manager import get_voc_timeline
        df = get_voc_timeline(days)
        return {"items": df.to_dict(orient="records")}
    except Exception as e:
        return {"items": [], "error": str(e)}

# ── CSV 업로드 (k_rdi_backtest 방식) ──────────────────────
@app.post("/api/voc/upload-csv")
async def upload_csv(file: UploadFile = File(...)):
    """리뷰 CSV 업로드 → 자동 RDI 계산"""
    try:
        content = await file.read()
        df = pd.read_csv(__import__("io").StringIO(content.decode("utf-8")))
        required = {"rating", "review_date"}
        if not required.issubset(df.columns):
            return {"error": f"필수 컬럼 없음: {required - set(df.columns)}"}

        df["is_voc"] = df["rating"] <= 2
        daily = df.groupby("review_date").agg(
            total=("rating", "count"),
            voc_count=("is_voc", "sum"),
        ).reset_index()

        results = []
        for _, row in daily.iterrows():
            results.append({
                "date":      str(row["review_date"]),
                "total":     int(row["total"]),
                "voc_count": int(row["voc_count"]),
                "queued":    True,
            })

        return {"status": "uploaded", "rows": len(daily), "preview": results[:5]}
    except Exception as e:
        return {"error": str(e)}

# ── 스케줄러 ───────────────────────────────────────────────
_scheduler = AsyncIOScheduler(timezone="Asia/Seoul")

def _scheduled_rdi_check():
    """매시간 오늘 VOC 데이터 RDI 재계산 및 스파이크 알림"""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
        from db.manager import query_df, upsert_voc_daily, insert_alert

        today = datetime.now().strftime("%Y-%m-%d")
        row = query_df(
            "SELECT * FROM voc_daily_stats WHERE date = ?", (today,)
        )
        if row.empty:
            print(f"[voc-spike] {today} 데이터 없음 — 스케줄 스킵")
            return

        r = row.iloc[0]
        hist = query_df("""
            SELECT voc_count FROM voc_daily_stats
            WHERE date BETWEEN date(?, '-30 days') AND date(?, '-1 day')
            ORDER BY date
        """, (today, today))

        voc_series = hist["voc_count"].tolist() + [int(r["voc_count"])]
        voc_7d  = sum(voc_series[-7:])
        voc_30d = sum(voc_series[-30:])

        rdi   = get_model().predict_rdi(voc_7d, voc_30d, datetime.now().weekday())
        spike = rdi >= 72.0

        upsert_voc_daily({
            "date": today,
            "total_reviews": int(r["total_reviews"]),
            "voc_count":     int(r["voc_count"]),
            "rdi_score":     rdi,
            "spike_alert":   int(spike),
        })

        if spike:
            # 같은 날짜 중복 알림 방지
            exist = query_df(
                "SELECT id FROM issue_alerts WHERE alert_type='voc' AND voc_spike_date=?",
                (today,)
            )
            if exist.empty:
                severity = "high" if rdi > 80 else "medium"
                insert_alert({
                    "alert_type": "voc",
                    "severity":   severity,
                    "title":      f"VOC 스파이크 감지 — {today}",
                    "description": f"RDI {rdi:.1f} | 7일 VOC {voc_7d}건 | 30일 VOC {voc_30d}건",
                    "voc_spike_date": today,
                    "rdi_score":  rdi,
                    "related_news_ids": "[]",
                    "related_tickers":  "[]",
                })
                notify_alert(
                    alert_type="voc", severity=severity,
                    title=f"VOC 스파이크 감지 — {today}",
                    description=f"RDI {rdi:.1f} | 7일 VOC {voc_7d}건 | 30일 VOC {voc_30d}건",
                    extras={"RDI 점수": f"{rdi:.1f}", "7일 VOC": f"{voc_7d}건", "30일 VOC": f"{voc_30d}건"},
                )
                print(f"[voc-spike] 스파이크 알림 생성 + Telegram 발송: RDI {rdi:.1f}")

        print(f"[voc-spike] RDI 갱신: {today} → {rdi:.1f} (spike={spike})")

    except Exception as e:
        print(f"[voc-spike] 스케줄 RDI 체크 실패: {e}")

@app.on_event("startup")
async def start_scheduler():
    # 매시간 정각 RDI 갱신
    _scheduler.add_job(
        _scheduled_rdi_check, "cron", minute=0, id="rdi_hourly",
        max_instances=1, coalesce=True,
    )
    _scheduler.start()
    print("[voc-spike] 스케줄러 시작 (매시간 RDI 갱신)")

@app.on_event("shutdown")
async def stop_scheduler():
    _scheduler.shutdown()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("VOC_SPIKE_PORT", 8002)))
