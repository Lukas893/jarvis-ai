# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // CONECTOR DE ACESSO REMOTO VIA TELEGRAM (SMARTPHONE LINK)
# Permite ao Senhor Lukas conversar com o Rafael pelo celular de qualquer lugar do mundo,
# solicitar resolução de APS, pesquisas e automação do PC mesmo estando fora de casa.
# ═══════════════════════════════════════════════════════════════════════════════════════════

import os
import time
import asyncio
import threading
import logging
from typing import Optional, Callable
import httpx

logger = logging.getLogger("RAFAEL_TELEGRAM")

class TelegramRemoteBridge:
    def __init__(self, ask_jarvis_fn: Optional[Callable] = None):
        self.ask_jarvis_fn = ask_jarvis_fn
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.allowed_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        self.is_running = False
        self.last_update_id = 0
        self.thread: Optional[threading.Thread] = None

    def send_message(self, chat_id: str, text: str):
        if not self.bot_token:
            return
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        try:
            with httpx.Client(timeout=10.0) as client:
                client.post(url, json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "Markdown"
                })
        except Exception:
            pass

    def start_polling(self):
        if not self.bot_token or self.is_running:
            return
        self.is_running = True

        def _poll_worker():
            logger.info("Ponte de comunicação móvel Telegram ativa. Pronto para receber ordens do celular.")
            url = f"https://api.telegram.org/bot{self.bot_token}/getUpdates"

            while self.is_running:
                try:
                    params = {"offset": self.last_update_id + 1, "timeout": 20}
                    with httpx.Client(timeout=25.0) as client:
                        resp = client.get(url, params=params)
                        if resp.status_code == 200:
                            data = resp.json()
                            for item in data.get("result", []):
                                self.last_update_id = item["update_id"]
                                msg = item.get("message", {})
                                text = msg.get("text", "").strip()
                                chat_id = str(msg.get("chat", {}).get("id", ""))

                                # Se houver restrição de chat_id e não bater, ignora
                                if self.allowed_chat_id and chat_id != self.allowed_chat_id:
                                    continue

                                if text and self.ask_jarvis_fn:
                                    # Processar a ordem do Senhor Lukas enviada pelo celular
                                    reply_text, cards = asyncio.run(self.ask_jarvis_fn(text))
                                    card_summary = ""
                                    if cards:
                                        card_summary = "\n\n" + "\n".join([f"• *{c.get('title', '')}*: {c.get('desc', '')}" for c in cards])
                                    
                                    full_reply = f"🤖 *J.A.R.V.I.S. (Núcleo de Anápolis)*\n\n{reply_text}{card_summary}"
                                    self.send_message(chat_id, full_reply)
                except Exception:
                    time.sleep(3)

        self.thread = threading.Thread(target=_poll_worker, daemon=True)
        self.thread.start()

telegram_bridge = TelegramRemoteBridge()
