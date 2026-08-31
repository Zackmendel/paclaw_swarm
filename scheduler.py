"""Scheduler & Reminder system for proactive assistant notifications (Phase 3 & 4).

Provides:
- ADK function tools: get_current_time, schedule_reminder, list_reminders, cancel_reminder
- Background polling loop: poll_and_fire() checks for due reminders/tasks
- ReminderService: DB-backed reminder management via Supabase / SQLite
"""

import logging
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from pa_agent.db import Reminder, SessionLocal, Task
from pa_agent.notifications import NotificationService

logger = logging.getLogger("scheduler")


# ---------------------------------------------------------------------------
# ADK Function Tools (registered on scheduler_agent)
# ---------------------------------------------------------------------------

def get_current_time() -> Dict:
    """Returns the current date and time in UTC (ISO 8601 format).
    Call this tool whenever you need to know the current time or resolve relative time expressions
    (such as 'in 30 minutes', 'tomorrow at 9am', or 'next Monday').
    """
    now = datetime.now(timezone.utc)
    return {
        "current_time_iso": now.isoformat(),
        "utc_time": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


def schedule_reminder(message: str, trigger_time_iso: str, user_id: str = "default") -> Dict:
    """Schedules a new reminder that will fire a notification at the specified time.

    Args:
        message: The reminder message text to deliver when it fires.
        trigger_time_iso: ISO 8601 datetime string for when the reminder should fire
            (e.g. '2025-01-15T14:30:00+00:00').
        user_id: The user ID to associate the reminder with.
    """
    session = SessionLocal()
    try:
        trigger_time = _parse_datetime(trigger_time_iso)
        if trigger_time is None:
            return {"status": "error", "message": f"Invalid datetime format: {trigger_time_iso}"}

        reminder = Reminder(
            id=str(uuid.uuid4()),
            user_id=user_id,
            message=message,
            trigger_time=trigger_time,
            status="pending",
        )
        session.add(reminder)
        session.commit()
        session.refresh(reminder)

        logger.info(f"[REMINDER CREATED] id={reminder.id} trigger={trigger_time.isoformat()}")
        return {
            "status": "success",
            "reminder": {
                "id": reminder.id,
                "message": reminder.message,
                "trigger_time": reminder.trigger_time.isoformat(),
                "status": reminder.status,
            },
        }
    except Exception as e:
        session.rollback()
        logger.error(f"[REMINDER CREATE ERROR] {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def list_reminders(user_id: str = "default", status: str = "pending") -> List[Dict]:
    """Lists reminders for a user, optionally filtered by status.

    Args:
        user_id: The user ID to list reminders for.
        status: Filter by status: 'pending', 'fired', 'cancelled', or 'all'.
    """
    session = SessionLocal()
    try:
        query = session.query(Reminder).filter(Reminder.user_id == user_id)
        if status and status != "all":
            query = query.filter(Reminder.status == status)
        reminders = query.order_by(Reminder.trigger_time.asc()).all()
        return [
            {
                "id": r.id,
                "message": r.message,
                "trigger_time": r.trigger_time.isoformat() if r.trigger_time else None,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reminders
        ]
    finally:
        session.close()


def cancel_reminder(reminder_id: str) -> Dict:
    """Cancels a scheduled reminder by ID so it will not fire.

    Args:
        reminder_id: The unique ID of the reminder to cancel.
    """
    session = SessionLocal()
    try:
        reminder = session.query(Reminder).filter(Reminder.id == reminder_id).first()
        if not reminder:
            return {"status": "error", "message": f"Reminder {reminder_id} not found."}
        if reminder.status != "pending":
            return {"status": "error", "message": f"Reminder is already '{reminder.status}', cannot cancel."}

        reminder.status = "cancelled"
        session.commit()
        logger.info(f"[REMINDER CANCELLED] id={reminder_id}")
        return {"status": "success", "message": f"Reminder {reminder_id} cancelled."}
    except Exception as e:
        session.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


# ---------------------------------------------------------------------------
# ReminderService — polling and firing logic
# ---------------------------------------------------------------------------

class ReminderService:
    """Manages scheduled event polling, firing, and proactive notifications."""

    @staticmethod
    def poll_and_fire() -> List[Dict]:
        """Polls for due reminders (trigger_time <= now AND status == 'pending'),
        marks them as 'fired', and sends notifications.

        Returns a list of fired reminder dicts.
        """
        session = SessionLocal()
        fired = []
        try:
            now = datetime.now(timezone.utc)
            due_reminders = (
                session.query(Reminder)
                .filter(Reminder.trigger_time <= now, Reminder.status == "pending")
                .all()
            )

            for reminder in due_reminders:
                reminder.status = "fired"
                session.commit()

                # Send notification
                notification_text = f"⏰ <b>Reminder:</b> {reminder.message}"
                result = NotificationService.send_notification(notification_text)
                logger.info(
                    f"[REMINDER FIRED] id={reminder.id} channel={result.get('channel', 'unknown')}"
                )
                fired.append({
                    "id": reminder.id,
                    "message": reminder.message,
                    "trigger_time": reminder.trigger_time.isoformat() if reminder.trigger_time else None,
                    "notification_channel": result.get("channel", "unknown"),
                })

            return fired
        except Exception as e:
            session.rollback()
            logger.error(f"[POLL_AND_FIRE ERROR] {e}")
            return fired
        finally:
            session.close()

    @staticmethod
    def poll_due_tasks() -> List[Dict]:
        """Polls for overdue pending tasks and sends proactive notifications."""
        session = SessionLocal()
        notified = []
        try:
            now = datetime.now(timezone.utc)
            due_tasks = (
                session.query(Task)
                .filter(Task.due_date <= now, Task.status == "pending")
                .all()
            )

            for task in due_tasks:
                notification_text = (
                    f"📋 <b>Overdue Task:</b> {task.title}\n"
                    f"Priority: {task.priority} | Due: {task.due_date.isoformat() if task.due_date else 'N/A'}"
                )
                result = NotificationService.send_notification(notification_text)
                logger.info(f"[OVERDUE TASK NOTIFIED] task_id={task.id} title={task.title}")
                notified.append({
                    "task_id": task.id,
                    "title": task.title,
                    "due_date": task.due_date.isoformat() if task.due_date else None,
                    "priority": task.priority,
                })

            return notified
        except Exception as e:
            logger.error(f"[POLL_DUE_TASKS ERROR] {e}")
            return notified
        finally:
            session.close()


# ---------------------------------------------------------------------------
# Background Scheduler Loop
# ---------------------------------------------------------------------------

_scheduler_thread: Optional[threading.Thread] = None
_scheduler_stop_event = threading.Event()


def _scheduler_loop(interval_seconds: int):
    """Internal loop function that runs in a background thread."""
    logger.info(f"[SCHEDULER] Background loop started (interval={interval_seconds}s)")
    while not _scheduler_stop_event.is_set():
        try:
            fired = ReminderService.poll_and_fire()
            if fired:
                logger.info(f"[SCHEDULER] Fired {len(fired)} reminder(s)")

            overdue = ReminderService.poll_due_tasks()
            if overdue:
                logger.info(f"[SCHEDULER] Notified {len(overdue)} overdue task(s)")

            if _scheduler_stop_event.is_set():
                break

            # Check and run daily morning briefing at scheduled time
            from pa_agent.briefing import check_and_run_daily_briefing
            daily_briefing = check_and_run_daily_briefing()
            if daily_briefing:
                logger.info("[SCHEDULER] Daily morning briefing generated and delivered.")

            if _scheduler_stop_event.is_set():
                break

            # Autonomous proactive events evaluation (Phase 13)
            try:
                from pa_agent.autonomous_engine import evaluate_all_autonomous_triggers
                evaluate_all_autonomous_triggers()
            except Exception as auto_e:
                logger.debug(f"[AUTONOMOUS TRIGGER EVALUATION SKIP]: {auto_e}")
        except Exception as e:
            logger.error(f"[SCHEDULER LOOP ERROR] {e}")

        _scheduler_stop_event.wait(timeout=interval_seconds)

    logger.info("[SCHEDULER] Background loop stopped")


def start_scheduler_loop(interval_seconds: int = 30) -> threading.Thread:
    """Starts the background scheduler polling loop in a daemon thread.

    Args:
        interval_seconds: How often to poll for due reminders/tasks.

    Returns:
        The background thread object.
    """
    global _scheduler_thread
    _scheduler_stop_event.clear()
    _scheduler_thread = threading.Thread(
        target=_scheduler_loop,
        args=(interval_seconds,),
        daemon=True,
        name="scheduler-loop",
    )
    _scheduler_thread.start()
    logger.info("[SCHEDULER] Started background scheduler thread")
    return _scheduler_thread


def stop_scheduler_loop():
    """Signals the background scheduler loop to stop."""
    global _scheduler_thread
    _scheduler_stop_event.set()
    if _scheduler_thread and _scheduler_thread.is_alive():
        _scheduler_thread.join(timeout=5)
        logger.info("[SCHEDULER] Stopped background scheduler thread")
    _scheduler_thread = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_datetime(dt_str: str) -> Optional[datetime]:
    """Parses an ISO 8601 datetime string, handling common edge cases."""
    if not dt_str:
        return None
    try:
        if dt_str.endswith("Z"):
            dt_str = dt_str[:-1] + "+00:00"
        return datetime.fromisoformat(dt_str)
    except (ValueError, TypeError):
        return None
