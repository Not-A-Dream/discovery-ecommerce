"""
Discovery E-Commerce Intelligence — 통합 알림 모듈
voc-spike / signal-stock / news-administor 공용

지원 채널:
  • Telegram Bot API (HTML 포맷)
  • Slack Incoming Webhook (Block Kit 포맷, 경영진용)
"""
import os
from datetime import datetime
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

# ── Telegram ───────────────────────────────────────────────
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Slack ──────────────────────────────────────────────────
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")

# 심각도별 아이콘 (Telegram HTML / Slack 공용)
_ICON = {"high": "🔴", "medium": "🟡", "low": "🟢"}
# Slack 심각도별 사이드바 색상
_SLACK_COLOR = {"high": "#E53935", "medium": "#FFB300", "low": "#43A047"}
# 알림 유형 한국어
_TYPE = {
    "voc":   "VOC 스파이크",
    "stock": "주가 신호",
    "news":  "뉴스 급등",
}


# ══════════════════════════════════════════════════════════
#  TELEGRAM
# ══════════════════════════════════════════════════════════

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


# ══════════════════════════════════════════════════════════
#  SLACK
# ══════════════════════════════════════════════════════════

def build_slack_blocks(
    alert_type:  str,
    severity:    str,
    title:       str,
    description: str = "",
    extras:      dict | None = None,
) -> dict:
    """
    Slack Block Kit 메시지 페이로드 생성 (경영진용).

    구조:
      ┌─────────────────────────────────────┐
      │ 🔴  [주가 신호] Amazon 급락 -5.2%   │  ← header
      │─────────────────────────────────────│
      │ 📌  현재가 $178.00 | 변동률 -5.20%  │  ← description
      │                                     │
      │  현재가   │  변동률   │  지역        │  ← extras (2열 fields)
      │  $178.00 │  -5.20%  │  US          │
      │─────────────────────────────────────│
      │ 🕐 02/25 14:30 · Discovery E-Commerce Intelligence │
      └─────────────────────────────────────┘
    """
    icon   = _ICON.get(severity, "⚪")
    label  = _TYPE.get(alert_type, alert_type.upper())
    color  = _SLACK_COLOR.get(severity, "#9E9E9E")
    now    = datetime.now().strftime("%m/%d %H:%M")

    # ── Blocks ────────────────────────────────────────────
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"{icon}  [{label}] {title}",
                "emoji": True,
            },
        },
    ]

    if description:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"📌  {description}",
            },
        })

    if extras:
        # extras 를 2열 fields 로 배치
        fields = [
            {"type": "mrkdwn", "text": f"*{k}*\n{v}"}
            for k, v in extras.items()
        ]
        # Slack section은 최대 10개 fields 지원; 2개씩 분리
        for i in range(0, len(fields), 10):
            blocks.append({
                "type": "section",
                "fields": fields[i:i + 10],
            })

    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [
            {
                "type": "mrkdwn",
                "text": f"🕐 {now}  ·  *Discovery E-Commerce Intelligence*",
            }
        ],
    })

    return {
        "attachments": [
            {
                "color":  color,
                "blocks": blocks,
            }
        ]
    }


def send_slack(
    alert_type:  str,
    severity:    str,
    title:       str,
    description: str = "",
    extras:      dict | None = None,
) -> bool:
    """
    Slack Incoming Webhook으로 Block Kit 메시지 발송.
    SLACK_WEBHOOK_URL 미설정 시 조용히 스킵.
    반환값: True(성공) / False(스킵·실패)
    """
    if not SLACK_WEBHOOK_URL:
        print("[Notifier] SLACK_WEBHOOK_URL 미설정 — 스킵")
        return False
    try:
        import requests
        payload = build_slack_blocks(alert_type, severity, title, description, extras)
        resp = requests.post(
            SLACK_WEBHOOK_URL,
            json=payload,
            timeout=10,
        )
        resp.raise_for_status()
        print(f"[Notifier] Slack 발송 완료")
        return True
    except Exception as e:
        print(f"[Notifier] Slack 발송 실패: {e}")
        return False


# ══════════════════════════════════════════════════════════
#  UNIFIED ENTRY POINT
# ══════════════════════════════════════════════════════════

def notify_alert(
    alert_type:  str,
    severity:    str,
    title:       str,
    description: str = "",
    extras:      dict | None = None,
) -> bool:
    """
    Telegram + Slack 동시 발송 원스탑 함수.

    usage:
        notify_alert("voc", "high", "VOC 급등", "RDI 78.4", {"RDI": 78.4})

    반환값: 하나 이상 채널 성공 시 True
    """
    tg_ok    = send_telegram(
        build_alert_message(alert_type, severity, title, description, extras)
    )
    slack_ok = send_slack(alert_type, severity, title, description, extras)
    return tg_ok or slack_ok
