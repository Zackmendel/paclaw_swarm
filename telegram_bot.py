"""Telegram Interface & Polling Adapter for Personal AI OS (Phase 4).

Features:
- Persistent Telegram User -> Internal User Mapping in database (user_mappings table)
- Direct routing to Google ADK Orchestrator Agent via InMemoryRunner
- Interactive inline approval buttons for pending approval actions (approvals table)
- Long-running task and system status inspection (/status command)
- Basic file & photo upload handling
"""

import asyncio
import logging
import os
import sys
from typing import Dict, List, Optional
from datetime import datetime, timezone
from dotenv import load_dotenv

# Ensure parent directory is in sys.path when script is executed directly
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.db import Approval, Reminder, SessionLocal, Task, UserMapping
from pa_agent.notifications import TELEGRAM_BOT_TOKEN
from pa_agent.scheduler import list_reminders
from pa_agent.task_tools import list_tasks

load_dotenv()
logger = logging.getLogger("telegram_bot")

# Global ADK runner instance for persistent in-memory session tracking
_adk_runner = None


def get_adk_runner():
    """Initializes and returns a singleton InMemoryRunner for the orchestrator."""
    global _adk_runner
    if _adk_runner is None:
        try:
            from google.adk.runners import InMemoryRunner
            _adk_runner = InMemoryRunner(agent=orchestrator_agent, app_name="pa_os")
        except Exception as e:
            logger.warning(f"[ADK RUNNER INIT]: Could not initialize InMemoryRunner: {e}")
            _adk_runner = None
    return _adk_runner


# ---------------------------------------------------------------------------
# 1. User Identity Mapping (Telegram User -> Internal User in DB)
# ---------------------------------------------------------------------------

def get_or_create_user_mapping(telegram_user_id: int, username: str = "") -> Dict:
    """Retrieves or creates persistent mapping from Telegram user ID to internal user ID."""
    session = SessionLocal()
    tg_str_id = str(telegram_user_id)
    try:
        mapping = session.query(UserMapping).filter(UserMapping.telegram_user_id == tg_str_id).first()
        if not mapping:
            internal_id = f"tg_{telegram_user_id}"
            mapping = UserMapping(
                telegram_user_id=tg_str_id,
                username=username or f"user_{telegram_user_id}",
                internal_user_id=internal_id,
            )
            session.add(mapping)
            session.commit()
            session.refresh(mapping)
            logger.info(f"[USER MAPPING CREATED] tg={tg_str_id} -> internal={internal_id}")

        return {
            "telegram_user_id": int(mapping.telegram_user_id),
            "username": mapping.username,
            "internal_user_id": mapping.internal_user_id,
        }
    except Exception as e:
        session.rollback()
        logger.error(f"[USER MAPPING ERROR] {e}")
        # Fallback to deterministic mapping if DB is unavailable
        return {
            "telegram_user_id": telegram_user_id,
            "username": username or f"user_{telegram_user_id}",
            "internal_user_id": f"tg_{telegram_user_id}",
        }
    finally:
        session.close()


def map_telegram_user_to_internal(telegram_user_id: int, username: str = "") -> Dict:
    """Convenience alias for get_or_create_user_mapping."""
    return get_or_create_user_mapping(telegram_user_id, username)


# ---------------------------------------------------------------------------
# 2. System Status & Long-running Task Summary (/status)
# ---------------------------------------------------------------------------

def get_user_status_summary(internal_user_id: str) -> str:
    """Generates an overview of pending tasks, active reminders, and approvals."""
    session = SessionLocal()
    try:
        # 1. Pending tasks
        pending_tasks = (
            session.query(Task)
            .filter(Task.status.in_(["pending", "in_progress"]))
            .order_by(Task.created_at.desc())
            .all()
        )
        # 2. Active scheduled reminders
        now = datetime.now(timezone.utc)
        active_reminders = (
            session.query(Reminder)
            .filter(Reminder.status == "pending")
            .order_by(Reminder.trigger_time.asc())
            .all()
        )
        # 3. Pending approvals
        pending_approvals = (
            session.query(Approval)
            .filter(Approval.status == "pending")
            .all()
        )

        status_text = "📊 <b>Personal AI OS — System Status</b>\n\n"
        
        # Task section
        status_text += f"📋 <b>Active Tasks ({len(pending_tasks)}):</b>\n"
        if not pending_tasks:
            status_text += "  <i>No pending tasks.</i>\n"
        else:
            for t in pending_tasks[:3]:
                due = f" (Due: {t.due_date.strftime('%b %d')})" if t.due_date else ""
                status_text += f"  • {t.title} [{t.priority.upper()}]{due}\n"
            if len(pending_tasks) > 3:
                status_text += f"  <i>...and {len(pending_tasks) - 3} more.</i>\n"

        status_text += "\n"

        # Reminders section
        status_text += f"⏰ <b>Scheduled Reminders ({len(active_reminders)}):</b>\n"
        if not active_reminders:
            status_text += "  <i>No pending reminders.</i>\n"
        else:
            for r in active_reminders[:3]:
                time_str = r.trigger_time.strftime("%b %d %H:%M UTC") if r.trigger_time else "TBD"
                status_text += f"  • {r.message} (⏰ {time_str})\n"
            if len(active_reminders) > 3:
                status_text += f"  <i>...and {len(active_reminders) - 3} more.</i>\n"

        status_text += "\n"

        # Approvals section
        status_text += f"🔐 <b>Pending Approvals ({len(pending_approvals)}):</b>\n"
        if not pending_approvals:
            status_text += "  <i>No actions awaiting approval.</i>\n"
        else:
            for a in pending_approvals[:3]:
                status_text += f"  • Action: <code>{a.action_type}</code> (ID: <code>{a.id[:8]}</code>)\n"

        return status_text
    except Exception as e:
        logger.error(f"[STATUS SUMMARY ERROR] {e}")
        return f"⚠️ <b>Error retrieving status:</b> {e}"
    finally:
        session.close()


# ---------------------------------------------------------------------------
# 3. Interactive Approval Workflows (/approvals & Callbacks)
# ---------------------------------------------------------------------------

def get_pending_approvals(user_id: str = "default") -> List[Dict]:
    """Retrieves pending approval records from database."""
    session = SessionLocal()
    try:
        approvals = session.query(Approval).filter(Approval.status == "pending").all()
        return [
            {
                "id": a.id,
                "action_type": a.action_type,
                "payload": a.payload,
                "user_id": a.user_id,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in approvals
        ]
    finally:
        session.close()


def handle_approval_decision(approval_id: str, decision: str) -> Dict:
    """Updates approval status to 'approved' or 'rejected'."""
    session = SessionLocal()
    try:
        approval = session.query(Approval).filter(Approval.id == approval_id).first()
        if not approval:
            return {"status": "error", "message": f"Approval request {approval_id} not found."}

        new_status = "approved" if decision in ["approve", "approved", "yes"] else "rejected"
        approval.status = new_status
        session.commit()
        logger.info(f"[APPROVAL DECISION] id={approval_id} decision={new_status}")
        return {
            "status": "success",
            "approval_id": approval_id,
            "decision": new_status,
            "action_type": approval.action_type,
        }
    except Exception as e:
        session.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def format_telegram_response(text: str) -> str:
    """Converts raw LLM markdown into clean, well-formatted Telegram HTML."""
    if not text:
        return ""
    
    import re
    
    # 1. Convert markdown code blocks ```lang ... ``` -> <pre><code>...</code></pre>
    def _code_block_sub(m):
        code = m.group(2).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f"<pre><code>{code}</code></pre>"
    text = re.sub(r'```(\w+)?\n?(.*?)```', _code_block_sub, text, flags=re.DOTALL)
    
    # 2. Convert headers (### Title -> <b>TITLE</b>)
    text = re.sub(r'^#{1,6}\s*(.+)$', r'<b>\1</b>', text, flags=re.MULTILINE)
    
    # 3. Convert **bold** -> <b>bold</b>
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    
    # 4. Convert *italic* or _italic_ -> <i>italic</i>
    text = re.sub(r'(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)', r'<i>\1</i>', text)
    text = re.sub(r'(?<!_)\_(?!_)(.*?)(?<!_)\_(?!_)', r'<i>\1</i>', text)
    
    # 5. Convert inline `code` -> <code>code</code>
    text = re.sub(r'`([^`\n]+)`', r'<code>\1</code>', text)
    
    # 6. Clean up list bullets (- item or * item -> • item)
    text = re.sub(r'^\s*[\-\*]\s+', '• ', text, flags=re.MULTILINE)
    
    # 7. Normalize multiple newlines
    text = re.sub(r'\n{3,}', '\n\n', text).strip()
    
    return text


async def process_telegram_message_async(telegram_user_id: int, message_text: str, username: str = "") -> str:
    """Routes incoming message through Google ADK Orchestrator agent runner."""
    user_info = get_or_create_user_mapping(telegram_user_id, username)
    internal_id = user_info["internal_user_id"]
    logger.info(f"[TELEGRAM MSG] User: {internal_id} | Content: '{message_text}'")

    runner = get_adk_runner()
    if runner is not None:
        try:
            from google.genai import types
            session_service = runner.session_service
            
            # Retrieve or create user session
            sessions = await session_service.list_sessions(app_name="pa_os", user_id=internal_id)
            if sessions and hasattr(sessions, "sessions") and sessions.sessions:
                session_id = sessions.sessions[0].id
            elif isinstance(sessions, list) and sessions:
                session_id = sessions[0].id
            else:
                new_session = await session_service.create_session(app_name="pa_os", user_id=internal_id)
                session_id = new_session.id

            content = types.Content(role="user", parts=[types.Part.from_text(text=message_text)])
            last_text = ""
            accumulated_texts = []
            
            async for event in runner.run_async(user_id=internal_id, session_id=session_id, new_message=content):
                if hasattr(event, "content") and event.content:
                    extracted = ""
                    if hasattr(event.content, "parts"):
                        for part in event.content.parts:
                            if hasattr(part, "text") and part.text:
                                extracted += part.text
                    elif isinstance(event.content, str):
                        extracted = event.content

                    if extracted and extracted != last_text:
                        last_text = extracted
                        accumulated_texts.append(extracted)

            # Use the final agent synthesis or non-duplicate accumulated text
            final_raw = accumulated_texts[-1] if accumulated_texts else last_text
            if final_raw:
                return format_telegram_response(final_raw)
        except Exception as e:
            import traceback
            logger.error(f"[ADK RUNNER EXECUTION EXCEPTION]: {e}\n{traceback.format_exc()}")
            return f"⚠️ <b>Agent Error</b>\n<code>{type(e).__name__}: {str(e)[:300]}</code>\n\nPlease try again or rephrase your request."

    # Fallback routing logic if ADK Runner / Vertex API is not reachable offline
    return format_telegram_response(handle_telegram_message_fallback(internal_id, message_text, user_info["username"]))


def handle_telegram_message_fallback(internal_user_id: str, message_text: str, username: str = "") -> str:
    """Deterministic routing fallback for tasks, reminders, and queries."""
    text_lower = message_text.lower()

    if "task" in text_lower or "to-do" in text_lower or "todo" in text_lower:
        if "what" in text_lower or "list" in text_lower or "show" in text_lower:
            tasks = list_tasks()
            if not tasks:
                return "📋 You currently have no tasks."
            reply = "📋 <b>Your Tasks:</b>\n"
            for idx, t in enumerate(tasks[:5], 1):
                reply += f"{idx}. {t['title']} [{t['status'].upper()}]\n"
            return reply
        elif "create" in text_lower or "add" in text_lower:
            from pa_agent.task_tools import create_task
            title = message_text.replace("create task", "").replace("add task", "").replace("Create a task to", "").strip() or "New Telegram Task"
            task_res = create_task(title=title)
            return f"✅ Task created: <b>{task_res['task']['title']}</b>"

    elif "remind" in text_lower:
        from pa_agent.scheduler import schedule_reminder
        from datetime import timedelta
        # Simple relative reminder parsing for fallback
        target_time = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        res = schedule_reminder(message=message_text, trigger_time_iso=target_time, user_id=internal_user_id)
        if res.get("status") == "success":
            return f"⏰ Reminder scheduled: <i>\"{message_text}\"</i>\nTrigger at: {res['reminder']['trigger_time']}"

    elif "schedule" in text_lower or "briefing" in text_lower:
        from pa_agent.briefing import generate_morning_briefing
        return generate_morning_briefing(user_id=internal_user_id)

    return f"🤖 <b>Personal AI OS</b>: I received your message but the AI engine is temporarily unavailable.\n\n💡 <i>Tip: Try again in a moment. If this persists, the model may need a redeploy.</i>\nQuery: \"{message_text}\""


def handle_telegram_message(telegram_user_id: int, message_text: str, username: str = "") -> str:
    """Synchronous entry point for processing Telegram text messages."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # In an already running async loop, run with fallback directly or task
            return handle_telegram_message_fallback(f"tg_{telegram_user_id}", message_text, username)
        else:
            return asyncio.run(process_telegram_message_async(telegram_user_id, message_text, username))
    except Exception:
        return handle_telegram_message_fallback(f"tg_{telegram_user_id}", message_text, username)


# ---------------------------------------------------------------------------
# 5. Telegram File / Media Upload Handling
# ---------------------------------------------------------------------------

def handle_file_upload(file_id: str, file_name: str, mime_type: str, file_size: int, caption: str = "") -> Dict:
    """Processes uploaded file metadata from Telegram."""
    logger.info(f"[FILE UPLOAD] name='{file_name}' mime={mime_type} size={file_size}b caption='{caption}'")
    return {
        "status": "success",
        "file_id": file_id,
        "file_name": file_name,
        "mime_type": mime_type,
        "file_size": file_size,
        "caption": caption,
        "message": f"📁 Received file: <b>{file_name}</b> ({file_size} bytes).",
    }


# ---------------------------------------------------------------------------
# 6. Telegram Application Handlers & Polling Setup
# ---------------------------------------------------------------------------

def run_telegram_bot_polling():
    """Starts Telegram Bot polling loop with handlers for commands, messages, approvals, and files."""
    if not TELEGRAM_BOT_TOKEN:
        print("[Telegram Bot] TELEGRAM_BOT_TOKEN not found in environment.")
        return

    try:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
        from telegram.request import HTTPXRequest
        from telegram.ext import (
            ApplicationBuilder,
            CallbackQueryHandler,
            CommandHandler,
            ContextTypes,
            MessageHandler,
            filters,
        )

        # Reads proxy URL from environment (e.g. TELEGRAM_PROXY=http://172.27.16.1:7890 or SOCKS5)
        proxy_url = os.getenv("TELEGRAM_PROXY") or os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
        
        request_kwargs: dict = {
            "connect_timeout": 30.0,
            "read_timeout": 30.0,
            "write_timeout": 30.0,
            "pool_timeout": 30.0,
        }
        if proxy_url:
            print(f"[Telegram Bot] Using proxy: {proxy_url}")
            request_kwargs["proxy"] = proxy_url

        t_request = HTTPXRequest(**request_kwargs)

        async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            user = update.effective_user
            if user:
                get_or_create_user_mapping(user.id, user.username or user.first_name)
                welcome_msg = (
                    f"👋 Welcome <b>{user.first_name}</b> to <b>Personal AI OS</b>!\n\n"
                    "I am your autonomous personal assistant. Here is what I can do:\n"
                    "• 📋 <b>Tasks:</b> <i>\"Create a task to review finances at 6 PM\"</i>\n"
                    "• ⏰ <b>Reminders:</b> <i>\"Remind me in 30 minutes to check email\"</i>\n"
                    "• 📊 <b>Status:</b> /status — View running tasks & pending reminders\n"
                    "• 🔐 <b>Approvals:</b> /approvals — Manage pending action approvals\n"
                    "• 📁 <b>Files:</b> Send documents or photos for processing"
                )
                if update.message:
                    await update.message.reply_html(welcome_msg)

        async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            help_text = (
                "📖 <b>Personal AI OS Commands:</b>\n\n"
                "/start — Introduction and user registration\n"
                "/status — Overview of active tasks, reminders, and system state\n"
                "/approvals — Review and approve/reject pending actions\n"
                "/tasks — List your active tasks\n"
                "/reminders — List your upcoming reminders\n"
                "/briefing — Generate today's morning briefing"
            )
            if update.message:
                await update.message.reply_html(help_text)

        async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            user = update.effective_user
            if user and update.message:
                user_info = get_or_create_user_mapping(user.id, user.username or "")
                summary = get_user_status_summary(user_info["internal_user_id"])
                await update.message.reply_html(summary)

        async def tasks_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if update.message:
                tasks = list_tasks()
                if not tasks:
                    await update.message.reply_html("📋 You currently have no tasks.")
                    return
                reply = "📋 <b>Your Tasks:</b>\n"
                for idx, t in enumerate(tasks[:10], 1):
                    reply += f"{idx}. {t['title']} [{t['status'].upper()}]\n"
                await update.message.reply_html(reply)

        async def reminders_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            user = update.effective_user
            if user and update.message:
                user_info = get_or_create_user_mapping(user.id, user.username or "")
                reminders = list_reminders(user_id=user_info["internal_user_id"], status="pending")
                if not reminders:
                    await update.message.reply_html("⏰ You have no pending reminders.")
                    return
                reply = "⏰ <b>Your Upcoming Reminders:</b>\n"
                for idx, r in enumerate(reminders[:10], 1):
                    reply += f"{idx}. {r['message']} (⏰ {r['trigger_time']})\n"
                await update.message.reply_html(reply)

        async def briefing_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            user = update.effective_user
            if user and update.message:
                user_info = get_or_create_user_mapping(user.id, user.username or "")
                from pa_agent.briefing import generate_morning_briefing
                briefing_text = generate_morning_briefing(user_id=user_info["internal_user_id"])
                await update.message.reply_html(briefing_text)

        async def approvals_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not update.message:
                return
            pending = get_pending_approvals()
            if not pending:
                await update.message.reply_html("🔐 <b>No pending approvals.</b> Everything is up to date!")
                return

            for a in pending:
                keyboard = [
                    [
                        InlineKeyboardButton("✅ Approve", callback_data=f"apprv_yes_{a['id']}"),
                        InlineKeyboardButton("❌ Reject", callback_data=f"apprv_no_{a['id']}"),
                    ]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                msg_text = (
                    f"⚠️ <b>Approval Request:</b>\n"
                    f"• <b>Action:</b> <code>{a['action_type']}</code>\n"
                    f"• <b>ID:</b> <code>{a['id'][:8]}</code>\n"
                    f"• <b>Details:</b> {a['payload'] or 'N/A'}"
                )
                await update.message.reply_html(msg_text, reply_markup=reply_markup)

        async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
            query = update.callback_query
            if not query:
                return
            await query.answer()
            data = query.data or ""

            if data.startswith("apprv_yes_"):
                approval_id = data.replace("apprv_yes_", "")
                res = handle_approval_decision(approval_id, "approve")
                await query.edit_message_text(f"✅ <b>Approved:</b> Action <code>{res.get('action_type', approval_id)}</code> executed.")
            elif data.startswith("apprv_no_"):
                approval_id = data.replace("apprv_no_", "")
                res = handle_approval_decision(approval_id, "reject")
                await query.edit_message_text(f"❌ <b>Rejected:</b> Action <code>{res.get('action_type', approval_id)}</code> was cancelled.")

        async def msg_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
            user = update.effective_user
            if user and update.message and update.message.text:
                response = await process_telegram_message_async(user.id, update.message.text, user.username or "")
                await update.message.reply_html(response)

        async def file_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
            message = update.message
            if not message:
                return
            caption = message.caption or ""
            if message.document:
                doc = message.document
                res = handle_file_upload(doc.file_id, doc.file_name or "document", doc.mime_type or "application/octet-stream", doc.file_size or 0, caption)
                await message.reply_html(res["message"])
            elif message.photo:
                photo = message.photo[-1]  # Highest resolution photo
                res = handle_file_upload(photo.file_id, "photo.jpg", "image/jpeg", photo.file_size or 0, caption)
                await message.reply_html(f"📸 Received photo ({photo.width}x{photo.height}). Acknowledged!")

        app = (
            ApplicationBuilder()
            .token(TELEGRAM_BOT_TOKEN)
            .request(t_request)
            .get_updates_request(t_request)
            .build()
        )
        app.add_handler(CommandHandler("start", start_cmd))
        app.add_handler(CommandHandler("help", help_cmd))
        app.add_handler(CommandHandler("status", status_cmd))
        app.add_handler(CommandHandler("tasks", tasks_cmd))
        app.add_handler(CommandHandler("reminders", reminders_cmd))
        app.add_handler(CommandHandler("briefing", briefing_cmd))
        app.add_handler(CommandHandler("approvals", approvals_cmd))
        app.add_handler(CallbackQueryHandler(callback_handler))
        app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), msg_handler))
        app.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, file_handler))

        print("[Telegram Bot] Starting polling loop with full command & interactive support...")
        app.run_polling(poll_interval=1.0, timeout=30, bootstrap_retries=-1, drop_pending_updates=True)
    except Exception as e:
        print(f"[Telegram Bot Exception]: {e}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_telegram_bot_polling()

