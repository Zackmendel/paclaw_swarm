"""Autonomous Event Engine for Proactive Monitoring and Autonomous Workflows (Phase 13).

Provides autonomous proactive triggers for:
- Calendar meeting preparation alerts (15-30 mins prior)
- Urgent email detection, automatic task creation, and alerting
- Task approaching deadline and overdue notifications
- Stock/crypto market volatility triggers on user watchlists
- Autonomous evening daily reviews
- Master evaluation runner
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

from pa_agent.db import SessionLocal, Task, TaskPriority, TaskStatus, WatchlistItem
from pa_agent.market_tools import analyze_asset, manage_watchlist
from pa_agent.notifications import NotificationService
from pa_agent.workspace_tools import list_calendar_events, search_email

logger = logging.getLogger("autonomous_engine")

def send_notification(msg: str, user_id: Optional[str] = None):
    return NotificationService.send_notification(msg)

StatusEnum = TaskStatus
PriorityEnum = TaskPriority

# Memory cache of triggered event IDs to prevent duplicate alerts
_TRIGGERED_EVENT_KEYS: Set[str] = set()

URGENT_KEYWORDS = ["urgent", "action required", "asap", "deadline", "important", "critical", "invoice"]


def clear_autonomous_cache():
    """Clears the event deduplication cache (useful for tests)."""
    _TRIGGERED_EVENT_KEYS.clear()


def check_calendar_meeting_alerts(user_id: str = "default") -> List[Dict]:
    """Scans for meetings starting within the next 30 minutes and dispatches prep alerts.

    Args:
        user_id: User identifier.
    """
    logger.info("[AUTONOMOUS] Checking upcoming calendar events.")
    alerts = []
    now = datetime.now(timezone.utc)
    time_max = (now + timedelta(minutes=30)).isoformat()

    cal_res = list_calendar_events(time_min_iso=now.isoformat(), time_max_iso=time_max, max_results=5)
    if cal_res.get("status") != "success":
        return alerts

    for evt in cal_res.get("events", []):
        evt_id = evt.get("id")
        summary = evt.get("summary", "Meeting")
        start_time = evt.get("start", "")

        event_key = f"cal_alert_{evt_id}"
        if event_key not in _TRIGGERED_EVENT_KEYS:
            _TRIGGERED_EVENT_KEYS.add(event_key)
            msg = (
                f"⏰ <b>Upcoming Meeting Alert</b>\n\n"
                f"• <b>Event:</b> {summary}\n"
                f"• <b>Start Time:</b> {start_time}\n"
                f"💡 <i>Tip: Review agenda and prepare notes.</i>"
            )
            send_notification(msg, user_id=user_id)
            alerts.append({"type": "calendar_meeting", "event_id": evt_id, "summary": summary})
            logger.info(f"[AUTONOMOUS CALENDAR ALERT] Fired for '{summary}'")

    return alerts


def check_urgent_inbox_triggers(user_id: str = "default") -> List[Dict]:
    """Polls unread emails for urgent keywords, summarizes them, auto-creates action tasks, and alerts user.

    Args:
        user_id: User identifier.
    """
    logger.info("[AUTONOMOUS] Scanning inbox for urgent triggers.")
    triggered_emails = []

    gmail_res = search_email(query="is:unread", max_results=5)
    if gmail_res.get("status") != "success":
        return triggered_emails

    session = SessionLocal()
    try:
        for email in gmail_res.get("emails", []):
            email_id = email.get("id")
            subject = email.get("subject", "")
            snippet = email.get("snippet", "")
            sender = email.get("sender", "Unknown Sender")

            # Check for urgency
            content_lower = f"{subject} {snippet}".lower()
            is_urgent = any(kw in content_lower for kw in URGENT_KEYWORDS)

            event_key = f"urgent_email_{email_id}"
            if is_urgent and event_key not in _TRIGGERED_EVENT_KEYS:
                _TRIGGERED_EVENT_KEYS.add(event_key)

                # 1. Autonomous Task Creation
                task_title = f"Action: {subject[:60]}"
                new_task = Task(
                    id=str(uuid.uuid4()),
                    title=task_title,
                    description=f"Auto-created from urgent email from {sender}.\n\nPreview: {snippet}",
                    status=StatusEnum.PENDING,
                    priority=PriorityEnum.URGENT,
                    due_date=datetime.now(timezone.utc) + timedelta(hours=24),
                    created_at=datetime.now(timezone.utc),
                    updated_at=datetime.now(timezone.utc),
                )
                session.add(new_task)
                session.commit()

                # 2. Dispatch Notification
                msg = (
                    f"🚨 <b>Urgent Email Received</b>\n\n"
                    f"• <b>From:</b> {sender}\n"
                    f"• <b>Subject:</b> {subject}\n"
                    f"• <b>Snippet:</b> <i>\"{snippet}\"</i>\n\n"
                    f"✅ <i>Autonomous task created:</i> <b>{task_title}</b>"
                )
                send_notification(msg, user_id=user_id)
                triggered_emails.append({
                    "email_id": email_id,
                    "subject": subject,
                    "created_task_id": new_task.id,
                })
                logger.info(f"[AUTONOMOUS EMAIL TRIGGER] Task created {new_task.id} for email '{subject}'")

    except Exception as e:
        session.rollback()
        logger.error(f"[AUTONOMOUS EMAIL TRIGGER ERROR]: {e}")
    finally:
        session.close()

    return triggered_emails


def check_task_deadline_alerts(user_id: str = "default") -> List[Dict]:
    """Scans for overdue tasks or tasks approaching deadlines within 2 hours.

    Args:
        user_id: User identifier.
    """
    logger.info("[AUTONOMOUS] Checking task deadlines.")
    alerts = []
    session = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        soon = now + timedelta(hours=2)

        pending_tasks = session.query(Task).filter(Task.status == StatusEnum.PENDING).all()

        for t in pending_tasks:
            if not t.due_date:
                continue

            due = t.due_date
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)

            event_key_overdue = f"task_overdue_{t.id}"
            event_key_soon = f"task_due_soon_{t.id}"

            if due < now and event_key_overdue not in _TRIGGERED_EVENT_KEYS:
                _TRIGGERED_EVENT_KEYS.add(event_key_overdue)
                msg = (
                    f"⚠️ <b>Task Overdue Alert</b>\n\n"
                    f"• <b>Task:</b> {t.title}\n"
                    f"• <b>Priority:</b> {t.priority.value if hasattr(t.priority, 'value') else t.priority}\n"
                    f"• <b>Due Date:</b> {due.strftime('%Y-%m-%d %H:%M UTC')}"
                )
                send_notification(msg, user_id=user_id)
                alerts.append({"type": "overdue", "task_id": t.id, "title": t.title})
                logger.info(f"[AUTONOMOUS TASK OVERDUE] Alert fired for '{t.title}'")

            elif now <= due <= soon and event_key_soon not in _TRIGGERED_EVENT_KEYS:
                _TRIGGERED_EVENT_KEYS.add(event_key_soon)
                msg = (
                    f"⏳ <b>Task Deadline Approaching (&lt; 2 Hours)</b>\n\n"
                    f"• <b>Task:</b> {t.title}\n"
                    f"• <b>Priority:</b> {t.priority.value if hasattr(t.priority, 'value') else t.priority}\n"
                    f"• <b>Due:</b> {due.strftime('%H:%M UTC')}"
                )
                send_notification(msg, user_id=user_id)
                alerts.append({"type": "deadline_soon", "task_id": t.id, "title": t.title})
                logger.info(f"[AUTONOMOUS TASK DEADLINE] Alert fired for '{t.title}'")

    except Exception as e:
        logger.error(f"[AUTONOMOUS TASK DEADLINE ERROR]: {e}")
    finally:
        session.close()

    return alerts


def check_market_volatility_triggers(
    user_id: str = "default",
    threshold_pct: float = 3.0,
) -> List[Dict]:
    """Monitors user watchlists for significant market price movements.

    Args:
        user_id: User identifier.
        threshold_pct: Percentage movement threshold to trigger alert (default 3.0%).
    """
    logger.info(f"[AUTONOMOUS] Checking market volatility triggers (threshold={threshold_pct}%).")
    alerts = []

    watchlist_res = manage_watchlist(action="list", user_id=user_id)
    symbols = watchlist_res.get("symbols", [])

    for sym in symbols:
        analysis = analyze_asset(sym, period="5d")
        if analysis.get("status") != "success":
            continue

        pct = analysis.get("period_return_pct", 0.0)
        curr_price = analysis.get("current_price", 0.0)

        if abs(pct) >= threshold_pct:
            event_key = f"market_volatility_{sym}_{datetime.now(timezone.utc).strftime('%Y%m%d')}"
            if event_key not in _TRIGGERED_EVENT_KEYS:
                _TRIGGERED_EVENT_KEYS.add(event_key)
                badge = "🟢 Up" if pct >= 0 else "🔴 Down"
                msg = (
                    f"📊 <b>Market Watch Trigger: {sym}</b>\n\n"
                    f"• <b>Direction:</b> {badge} <b>{pct:+.2f}%</b> (5D)\n"
                    f"• <b>Current Price:</b> ${curr_price:,.2f}\n"
                    f"• <b>Market Cap:</b> {analysis.get('formatted_market_cap', 'N/A')}"
                )
                send_notification(msg, user_id=user_id)
                alerts.append({"symbol": sym, "return_pct": pct, "price": curr_price})
                logger.info(f"[AUTONOMOUS MARKET ALERT] Triggered for {sym} ({pct:+.2f}%)")

    return alerts


def generate_evening_review(user_id: str = "default") -> str:
    """Generates and delivers an autonomous evening review of the day's accomplishments.

    Args:
        user_id: User identifier.
    """
    logger.info("[AUTONOMOUS] Generating evening review.")
    session = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        today_start = datetime(now.year, now.month, now.day, 0, 0, 0, tzinfo=timezone.utc)

        # Completed tasks today
        completed_today = (
            session.query(Task)
            .filter(Task.status == StatusEnum.COMPLETED, Task.completed_at >= today_start)
            .all()
        )

        # Remaining pending tasks
        pending = session.query(Task).filter(Task.status == StatusEnum.PENDING).all()

        lines = [
            "🌙 <b>Good Evening! Daily Executive Review</b>",
            f"📅 <i>{now.strftime('%A, %B %d, %Y')}</i>\n",
            f"✅ <b>Completed Today ({len(completed_today)}):</b>",
        ]
        if completed_today:
            for t in completed_today[:5]:
                lines.append(f"  • {t.title}")
        else:
            lines.append("  • <i>No tasks marked complete today.</i>")

        lines.append(f"\n📋 <b>Carried Over / In Backlog ({len(pending)}):</b>")
        if pending:
            for t in pending[:5]:
                lines.append(f"  • [{t.priority.value if hasattr(t.priority, 'value') else t.priority}] {t.title}")
        else:
            lines.append("  • <i>Inbox zero! All tasks completed.</i>")

        lines.append("\n💡 <i>Rest well and recharge for tomorrow!</i>")
        review_text = "\n".join(lines)

        send_notification(review_text, user_id=user_id)
        return review_text
    finally:
        session.close()


def evaluate_all_autonomous_triggers(user_id: str = "default") -> Dict[str, Any]:
    """Master autonomous evaluation loop called by background scheduler.

    Args:
        user_id: User identifier.
    """
    logger.info("[AUTONOMOUS] Evaluating all autonomous event triggers.")
    cal_alerts = check_calendar_meeting_alerts(user_id=user_id)
    email_alerts = check_urgent_inbox_triggers(user_id=user_id)
    deadline_alerts = check_task_deadline_alerts(user_id=user_id)
    market_alerts = check_market_volatility_triggers(user_id=user_id, threshold_pct=3.0)

    total_fired = len(cal_alerts) + len(email_alerts) + len(deadline_alerts) + len(market_alerts)
    logger.info(f"[AUTONOMOUS EVALUATION COMPLETE] Total alerts triggered: {total_fired}")

    return {
        "status": "success",
        "total_alerts_fired": total_fired,
        "calendar_alerts": cal_alerts,
        "email_alerts": email_alerts,
        "deadline_alerts": deadline_alerts,
        "market_alerts": market_alerts,
    }
