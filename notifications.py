"""Notification Service Abstraction & Telegram Dispatcher (Phase 3).

Provides:
- NotificationService: send_notification() with Telegram + local fallback
- send_reminder_notification(): formatted reminder delivery
- Retry logic for transient network errors
"""

import logging
import os
import time
from typing import Dict, Optional

import requests
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger("notifications")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


class NotificationService:
    """Notification abstraction for sending alerts via Telegram and local logs."""

    @staticmethod
    def send_notification(
        message: str,
        chat_id: Optional[str] = None,
        max_retries: int = 1,
        retry_delay: float = 2.0,
    ) -> Dict:
        """Sends a notification to Telegram if configured, with retry and local fallback.

        Args:
            message: The notification text (supports HTML formatting).
            chat_id: Override Telegram chat ID. Uses TELEGRAM_CHAT_ID env var if not set.
            max_retries: Number of retries on transient network errors.
            retry_delay: Seconds to wait between retries.
        """
        target_chat = chat_id or TELEGRAM_CHAT_ID

        if TELEGRAM_BOT_TOKEN and target_chat:
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
            payload = {"chat_id": target_chat, "text": message, "parse_mode": "HTML"}

            for attempt in range(max_retries + 1):
                try:
                    res = requests.post(url, json=payload, timeout=10)
                    if res.status_code == 200:
                        logger.info(f"[TELEGRAM OK] chat_id={target_chat}")
                        return {"status": "success", "channel": "telegram", "response": res.json()}
                    else:
                        logger.warning(
                            f"[TELEGRAM HTTP {res.status_code}] {res.text[:200]}"
                        )
                except requests.exceptions.ConnectionError as e:
                    logger.warning(f"[TELEGRAM CONN ERROR] attempt={attempt+1}/{max_retries+1}: {e}")
                except requests.exceptions.Timeout as e:
                    logger.warning(f"[TELEGRAM TIMEOUT] attempt={attempt+1}/{max_retries+1}: {e}")
                except Exception as e:
                    logger.error(f"[TELEGRAM ERROR] {e}")
                    break  # Don't retry on unexpected errors

                if attempt < max_retries:
                    time.sleep(retry_delay)

        # Local logging fallback
        logger.info(f"[LOCAL NOTIFICATION]: {message[:100]}...")
        print(f"[LOCAL NOTIFICATION]: {message}")
        return {"status": "success", "channel": "local", "message": message}

    @staticmethod
    def send_reminder_notification(reminder: Dict, chat_id: Optional[str] = None) -> Dict:
        """Formats and sends a reminder notification.

        Args:
            reminder: Dict with 'message', 'trigger_time', and optionally 'id'.
            chat_id: Override Telegram chat ID.
        """
        text = f"⏰ <b>Reminder:</b> {reminder.get('message', 'No message')}"
        if reminder.get("trigger_time"):
            text += f"\n🕐 Scheduled for: {reminder['trigger_time']}"
        return NotificationService.send_notification(text, chat_id=chat_id)
