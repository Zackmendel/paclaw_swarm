"""Morning Briefing Job generator & Multi-source Synthesizer (Phase 6).

Synthesizes:
1. Google Calendar: Today's scheduled events and meetings
2. Priority Tasks: Urgent and high-priority pending items
3. Overdue Tasks: Deadlines that have already passed
4. Important Emails: Recent unread messages from Gmail
5. Active Projects: Current ongoing projects and milestones

Delivers executive summary via NotificationService and logs to Supabase briefing_logs table.
"""

import logging
import uuid
from datetime import datetime, time, timedelta, timezone
from typing import Dict, List, Optional

from pa_agent.db import BriefingLog, Project, SessionLocal, Task
from pa_agent.notifications import NotificationService
from pa_agent.workspace_tools import list_calendar_events, search_email

logger = logging.getLogger("briefing")


def _is_overdue(due_date: Optional[datetime], now_utc: datetime) -> bool:
    if not due_date:
        return False
    if due_date.tzinfo is None:
        due_date = due_date.replace(tzinfo=timezone.utc)
    return due_date < now_utc


def generate_morning_briefing(user_id: str = "default") -> str:
    """Gathers multi-source context (Calendar, Tasks, Overdue, Emails, Projects)
    and generates a structured executive morning briefing.

    Args:
        user_id: The internal user ID to generate the briefing for.
    """
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%A, %B %d, %Y")
    
    # 1. Gather Today's Calendar Events
    start_of_day = datetime.combine(now.date(), time.min, tzinfo=timezone.utc).isoformat()
    end_of_day = datetime.combine(now.date(), time.max, tzinfo=timezone.utc).isoformat()
    
    cal_res = list_calendar_events(time_min_iso=start_of_day, time_max_iso=end_of_day, max_results=10)
    calendar_events = cal_res.get("events", []) if cal_res.get("status") == "success" else []

    # 2. Gather Tasks & Overdue Items from Database
    session = SessionLocal()
    pending_tasks = []
    overdue_tasks = []
    active_projects = []
    try:
        all_pending = (
            session.query(Task)
            .filter(Task.status.in_(["pending", "in_progress"]))
            .order_by(Task.due_date.asc().nullslast(), Task.created_at.desc())
            .all()
        )
        for t in all_pending:
            if _is_overdue(t.due_date, now):
                overdue_tasks.append(t)
            else:
                pending_tasks.append(t)

        active_projects = session.query(Project).filter(Project.status == "active").all()
    except Exception as e:
        logger.error(f"[BRIEFING DB QUERY ERROR]: {e}")
    finally:
        session.close()

    # 3. Gather Recent Unread Emails
    email_res = search_email(query="is:unread", max_results=3)
    unread_emails = email_res.get("messages", []) if email_res.get("status") == "success" else []

    # ---------------------------------------------------------------------------
    # 4. Build Structured Synthesis
    # ---------------------------------------------------------------------------
    lines = []
    lines.append(f"☀️ <b>Good Morning! Executive Morning Briefing</b>")
    lines.append(f"📅 <i>{today_str}</i>\n")

    # Section 1: Calendar Schedule
    lines.append("🗓️ <b>Today's Schedule & Meetings:</b>")
    if not calendar_events:
        if cal_res.get("status") == "unauthorized":
            lines.append("  • <i>Google Calendar not connected.</i>")
        else:
            lines.append("  • <i>No meetings scheduled for today. Clean focus time!</i>")
    else:
        for ev in calendar_events:
            start_time = ev.get("start", "")
            if "T" in str(start_time):
                time_part = str(start_time).split("T")[1][:5] + " UTC"
            else:
                time_part = "All Day"
            summary = ev.get("summary", "Untitled Event")
            lines.append(f"  • <b>{time_part}</b> — {summary}")
    lines.append("")

    # Section 2: Overdue Tasks (if any)
    if overdue_tasks:
        lines.append(f"⚠️ <b>Overdue Deadlines ({len(overdue_tasks)}):</b>")
        for ot in overdue_tasks[:3]:
            due_str = ot.due_date.strftime("%b %d") if ot.due_date else "Past"
            lines.append(f"  • ❗️ <b>{ot.title}</b> (Was due: {due_str})")
        if len(overdue_tasks) > 3:
            lines.append(f"  • <i>...and {len(overdue_tasks) - 3} more overdue items.</i>")
        lines.append("")

    # Section 3: Priority Pending Tasks
    lines.append(f"📋 <b>Key Focus Tasks ({len(pending_tasks)} pending):</b>")
    if not pending_tasks:
        lines.append("  • <i>No pending tasks on your radar.</i>")
    else:
        # Prioritize urgent/high first
        high_priority = [t for t in pending_tasks if t.priority in ["urgent", "high"]]
        standard_priority = [t for t in pending_tasks if t.priority not in ["urgent", "high"]]
        display_tasks = (high_priority + standard_priority)[:4]

        for pt in display_tasks:
            p_badge = f"[{pt.priority.upper()}]" if pt.priority in ["urgent", "high"] else ""
            lines.append(f"  • {pt.title} <b>{p_badge}</b>")
        if len(pending_tasks) > 4:
            lines.append(f"  • <i>...and {len(pending_tasks) - 4} other tasks in queue.</i>")
    lines.append("")

    # Section 4: Unread Emails
    if unread_emails:
        lines.append(f"✉️ <b>Important Unread Emails ({len(unread_emails)}):</b>")
        for em in unread_emails:
            sender = em.get("from", "Unknown").split("<")[0].strip()
            subject = em.get("subject", "No Subject")
            lines.append(f"  • <b>{sender}</b>: {subject}")
        lines.append("")

    # Section 5: Active Projects
    if active_projects:
        lines.append(f"🚀 <b>Active Projects ({len(active_projects)}):</b>")
        proj_names = ", ".join([str(p.name) for p in active_projects[:3]])
        lines.append(f"  • {proj_names}")
        lines.append("")

    lines.append("💡 <i>Have a productive and focused day!</i>")
    return "\n".join(lines)


def run_morning_briefing_job(user_id: str = "default", send_telegram: bool = True) -> str:
    """Executes morning briefing synthesis, dispatches notification, and logs execution to database.

    Args:
        user_id: The internal user ID.
        send_telegram: Whether to deliver via NotificationService.
    """
    briefing_text = generate_morning_briefing(user_id=user_id)

    if send_telegram:
        NotificationService.send_notification(briefing_text)

    # Record delivery in Supabase briefing_logs table
    session = SessionLocal()
    try:
        log_entry = BriefingLog(
            id=str(uuid.uuid4()),
            user_id=user_id,
            briefing_content=briefing_text,
            status="delivered" if send_telegram else "generated",
        )
        session.add(log_entry)
        session.commit()
        logger.info(f"[BRIEFING DELIVERED] user={user_id} id={log_entry.id}")
    except Exception as e:
        session.rollback()
        logger.error(f"[BRIEFING LOG DB ERROR]: {e}")
    finally:
        session.close()

    return briefing_text


def check_and_run_daily_briefing(user_id: str = "default", target_hour_utc: int = 6) -> Optional[str]:
    """Checks if today's briefing has been delivered. If not and past target hour, delivers it.

    Args:
        user_id: Internal user ID.
        target_hour_utc: UTC hour (0-23) to trigger briefing (default 6 for 06:00 UTC).
    """
    now = datetime.now(timezone.utc)
    if now.hour < target_hour_utc:
        return None

    session = SessionLocal()
    try:
        start_of_today = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
        existing_log = (
            session.query(BriefingLog)
            .filter(
                BriefingLog.user_id == user_id,
                BriefingLog.delivered_at >= start_of_today,
            )
            .first()
        )
        if existing_log:
            return None  # Already delivered today

        logger.info(f"[SCHEDULER] Triggering autonomous daily morning briefing for user={user_id}")
        return run_morning_briefing_job(user_id=user_id, send_telegram=True)
    except Exception as e:
        logger.error(f"[DAILY BRIEFING CHECK ERROR]: {e}")
        return None
    finally:
        session.close()
