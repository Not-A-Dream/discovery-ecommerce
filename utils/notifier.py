"""
Discovery E-Commerce Intelligence — Telegram 알림 모듈
voc-spike / signal-stock / news-administor 공용
"""
import os
from datetime import datetime
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

TELEGRAM_TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# 심각도별 아이콘
_ICON = {"high": "🔴", "medium": "🟡", "low": "🟢"}
# 알림 유형 한국어
_TYPE = {
    "voc":   "VOC 스파이크",
    "stock": "주가 신호",
    "news":  "뉴스 급등",
}


def send_telegram(text: str) -> bool:
    """
    Telegram Bot API로 메시지 발송.
    환경변수 미설정 시 조용히 스킵 (에러 X).
    반환값: True(성공) / False(스킵·실패)
    """
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("[Notifier] TELEGRAM_BOT_TOKEN 또는 TELEGRAM_CHAT_ID 미설정 — 스킵")
        return False
    try:
        import requests
        resp = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={
                "chat_id":    TELEGRAM_CHAT_ID,
                "text":       text,
                "parse_mode": "HTML",
            },
            timeout=10,
        )
        resp.raise_for_status()
        print(f"[Notifier] Telegram 발송 완료 → chat_id={TELEGRAM_CHAT_ID}")
        return True
    except Exception as e:
        print(f"[Notifier] Telegram 발송 실패: {e}")
        return False


def build_alert_message(
    alert_type: str,
    severity:   str,
    title:      str,
    description: str = "",
    extras:     dict | None = None,
) -> str:
    """
    표준 Telegram 알림 메시지 생성.

    예시 출력:
      🔴 [VOC 스파이크] 쿠팡 배송 VOC 급등 — RDI 78.4
      📌 RDI 78.4 | 7일 VOC 350건 | ...
      • RDI: 78.4
      • 임계치: 72.0
      🕐 02/25 14:30
    """
    icon  = _ICON.get(severity, "⚪")
    label = _TYPE.get(alert_type, alert_type.upper())
    now   = datetime.now().strftime("%m/%d %H:%M")

    lines = [f"{icon} <b>[{label}] {title}</b>"]
    if description:
        lines.append(f"📌 {description}")
    if extras:
        for k, v in extras.items():
            lines.append(f"• {k}: {v}")
    lines.append(f"<i>🕐 {now} | Discovery E-Commerce Intelligence</i>")

    return "\n".join(lines)


def notify_alert(
    alert_type:  str,
    severity:    str,
    title:       str,
    description: str = "",
    extras:      dict | None = None,
) -> bool:
    """
    알림 메시지 빌드 후 Telegram 발송 원스텁 함수.
    usage:
        notify_alert("voc", "high", "VOC 급등", "RDI 78.4", {"RDI": 78.4})
    """
    msg = build_alert_message(alert_type, severity, title, description, extras)
    return send_telegram(msg)
