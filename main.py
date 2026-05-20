"""
WhatsApp Webhook Server для GREEN-API
======================================
Установка:
    pip install fastapi uvicorn requests

Запуск:
    python main.py

Настройка:
    1. Укажите INSTANCE_ID и API_TOKEN ниже (или через .env)
    2. Запустите сервер
    3. Пробросьте порт наружу (ngrok http 8000) и скопируйте URL
    4. В личном кабинете GREEN-API: Settings → Webhook URL = https://XXX.ngrok.io/webhook
"""

import json
import logging
import requests
from datetime import datetime
from typing import Any

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from config import API_TOKEN, INSTANCE_ID, GREEN_API_URL


# ══════════════════════════════════════════════════════════════════════════════
# ▶ НАСТРОЙКИ
# ══════════════════════════════════════════════════════════════════════════════


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

app = FastAPI(title="GREEN-API Webhook Server", version="1.0.0")


# ── Вспомогательная функция отправки ответа ───────────────────────────────────

def send_message(chat_id: str, text: str) -> dict:
    """
    Отправляет текстовое сообщение в указанный чат.
    chat_id — например "79991234567@c.us" или "79991234567-1234567890@g.us" для групп.
    """
    url  = f"{GREEN_API_URL}/sendMessage/{API_TOKEN}"
    data = {"chatId": chat_id, "message": text}
    try:
        resp = requests.post(url, json=data, timeout=10)
        resp.raise_for_status()
        log.info(f"📨 Отправлено в {chat_id}: {text!r}")
        return resp.json()
    except requests.RequestException as e:
        log.error(f"Ошибка отправки в {chat_id}: {e}")
        return {}


# ── Маршруты ──────────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "status":      "ok",
        "instance_id": INSTANCE_ID,
        "message":     "GREEN-API Webhook Server работает",
    }


@app.post("/webhook")
async def webhook(request: Request):
    """
    Принимает уведомления от GREEN-API.
    Укажите этот URL в настройках инстанса: https://ВАШ_ДОМЕН/webhook
    """
    try:
        body: dict[str, Any] = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    type_webhook = body.get("typeWebhook", "")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    handlers = {
        "incomingMessageReceived":    handle_incoming_message,
        "outgoingAPIMessageReceived": handle_incoming_message,
        "outgoingMessageStatus":      handle_outgoing_status,
        "stateInstanceChanged":       handle_state_change,
        "incomingCall":               handle_incoming_call,
    }

    handler = handlers.get(type_webhook)
    if handler:
        handler(body, ts)
    else:
        log.info(f"[{ts}] ℹ️  Событие: {type_webhook}")

    return JSONResponse(content={"status": "ok"})


# ── Обработчики ───────────────────────────────────────────────────────────────

def handle_incoming_message(body: dict, ts: str):
    sender_data  = body.get("senderData", {})
    message_data = body.get("messageData", {})

    sender   = sender_data.get("sender", "—")      # 79991234567@c.us
    chat_id  = sender_data.get("chatId", sender)   # для групп отличается от sender
    name     = sender_data.get("senderName", "—")
    msg_type = message_data.get("typeMessage", "—")

    if msg_type == "textMessage":
        text = message_data.get("textMessageData", {}).get("textMessage", "")
        log.info(f"[{ts}] 💬 [{name}] ({sender}): {text}")

        # ── Здесь ваша логика ответа ──────────────────────────────────────
        # Пример: эхо-бот — отвечает тем же текстом
        # send_message(chat_id, f"Получил: {text}")
        # ─────────────────────────────────────────────────────────────────

    elif msg_type == "extendedTextMessage":
        text = message_data.get("extendedTextMessageData", {}).get("text", "")
        log.info(f"[{ts}] 🔗 [{name}] ({sender}): {text}")

    elif msg_type == "imageMessage":
        data = message_data.get("fileMessageData", {})
        log.info(f"[{ts}] 🖼️  [{name}] ({sender}) Фото. Подпись: {data.get('caption')!r}  URL: {data.get('downloadUrl')}")

    elif msg_type == "videoMessage":
        data = message_data.get("fileMessageData", {})
        log.info(f"[{ts}] 🎬 [{name}] ({sender}) Видео. URL: {data.get('downloadUrl')}")

    elif msg_type in ("audioMessage", "voiceMessage"):
        url = message_data.get("fileMessageData", {}).get("downloadUrl", "")
        log.info(f"[{ts}] 🎤 [{name}] ({sender}) Аудио. URL: {url}")

    elif msg_type == "documentMessage":
        data = message_data.get("fileMessageData", {})
        log.info(f"[{ts}] 📎 [{name}] ({sender}) Файл: {data.get('fileName')}  URL: {data.get('downloadUrl')}")

    elif msg_type == "locationMessage":
        loc = message_data.get("locationMessageData", {})
        log.info(f"[{ts}] 📍 [{name}] ({sender}) Геолокация: {loc.get('latitude')}, {loc.get('longitude')}")

    elif msg_type == "contactMessage":
        c = message_data.get("contactMessageData", {})
        log.info(f"[{ts}] 👤 [{name}] ({sender}) Контакт: {c.get('displayName')}")

    elif msg_type == "stickerMessage":
        log.info(f"[{ts}] 🎨 [{name}] ({sender}) Стикер")

    elif msg_type == "reactionMessage":
        r = message_data.get("reactionMessage", {})
        log.info(f"[{ts}] 😀 [{name}] ({sender}) Реакция: {r.get('reaction')}")

    else:
        log.info(f"[{ts}] ❓ [{name}] ({sender}) Тип: {msg_type}")
        log.debug(json.dumps(message_data, ensure_ascii=False, indent=2))


def handle_outgoing_status(body: dict, ts: str):
    status = body.get("status", "—")
    emoji  = {"sent": "📤", "delivered": "📬", "read": "👁️", "failed": "❌"}.get(status, "ℹ️")
    log.info(f"[{ts}] {emoji} [{body.get('chatId')}] Статус: {status}")


def handle_state_change(body: dict, ts: str):
    state = body.get("stateInstance", "—")
    emoji = {"authorized": "✅", "notAuthorized": "🔒", "blocked": "🚫", "sleepMode": "😴"}.get(state, "🔄")
    log.info(f"[{ts}] {emoji} Состояние инстанса: {state}")


def handle_incoming_call(body: dict, ts: str):
    log.info(f"[{ts}] 📞 Входящий звонок от {body.get('from', '—')}")


# ── Запуск ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    if API_TOKEN == "ВАШ_ТОКЕН":
        log.warning("⚠️  Не забудьте вставить API_TOKEN в начало файла!")

    log.info(f"🔑 Instance ID : {INSTANCE_ID}")
    log.info(f"🔑 API Token   : {API_TOKEN[:8]}{'*' * max(0, len(API_TOKEN)-8)}")
    log.info("🚀 Сервер запускается на http://0.0.0.0:8000")
    log.info("📌 Webhook URL : https://ВАШ_ДОМЕН/webhook")
    log.info("💡 Локально    : ngrok http 8000  →  скопируйте https-ссылку")

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)