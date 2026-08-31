"""Comprehensive unit tests for Phase 3 Scheduler + Notifications.

Tests cover:
- Reminder CRUD (schedule, list, cancel) with DB persistence
- Poll & fire: past-due reminders transition to 'fired'
- Overdue task polling
- Notification service (Telegram mocked + local fallback)
- Morning briefing generation and DB logging
- Background scheduler loop start/stop
"""

import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

# Force SQLite for tests so we don't need Supabase connectivity
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")

from pa_agent.db import Base, BriefingLog, Reminder, SessionLocal, Task, engine
from pa_agent.scheduler import (
    ReminderService,
    cancel_reminder,
    list_reminders,
    schedule_reminder,
    start_scheduler_loop,
    stop_scheduler_loop,
)
from pa_agent.notifications import NotificationService
from pa_agent.briefing import generate_morning_briefing, run_morning_briefing_job


def _reset_db():
    """Recreate all tables in the in-memory SQLite database."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestReminderCRUD(unittest.TestCase):
    """Tests for schedule_reminder, list_reminders, cancel_reminder tools."""

    def setUp(self):
        _reset_db()

    def test_schedule_reminder_success(self):
        future_time = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        result = schedule_reminder("Buy groceries", future_time, user_id="test_user")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["reminder"]["message"], "Buy groceries")
        self.assertEqual(result["reminder"]["status"], "pending")

    def test_schedule_reminder_invalid_time(self):
        result = schedule_reminder("Bad reminder", "not-a-date", user_id="test_user")
        self.assertEqual(result["status"], "error")
        self.assertIn("Invalid datetime", result["message"])

    def test_list_reminders(self):
        future_time = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        schedule_reminder("Reminder 1", future_time, user_id="test_user")
        schedule_reminder("Reminder 2", future_time, user_id="test_user")

        reminders = list_reminders(user_id="test_user", status="pending")
        self.assertEqual(len(reminders), 2)
        self.assertEqual(reminders[0]["message"], "Reminder 1")

    def test_list_reminders_empty(self):
        reminders = list_reminders(user_id="nobody", status="pending")
        self.assertEqual(len(reminders), 0)

    def test_cancel_reminder(self):
        future_time = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        created = schedule_reminder("Cancel me", future_time, user_id="test_user")
        reminder_id = created["reminder"]["id"]

        result = cancel_reminder(reminder_id)
        self.assertEqual(result["status"], "success")

        # Verify it's cancelled
        reminders = list_reminders(user_id="test_user", status="cancelled")
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders[0]["id"], reminder_id)

    def test_cancel_nonexistent_reminder(self):
        result = cancel_reminder("nonexistent-id")
        self.assertEqual(result["status"], "error")
        self.assertIn("not found", result["message"])

    def test_cancel_already_fired(self):
        past_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        created = schedule_reminder("Past reminder", past_time, user_id="test_user")
        reminder_id = created["reminder"]["id"]

        # Fire it
        ReminderService.poll_and_fire()

        # Try to cancel — should fail
        result = cancel_reminder(reminder_id)
        self.assertEqual(result["status"], "error")
        self.assertIn("already", result["message"])


class TestPollAndFire(unittest.TestCase):
    """Tests for the polling and firing mechanism."""

    def setUp(self):
        _reset_db()

    def test_poll_fires_due_reminder(self):
        past_time = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        created = schedule_reminder("Due reminder", past_time, user_id="test_user")
        reminder_id = created["reminder"]["id"]

        fired = ReminderService.poll_and_fire()
        self.assertEqual(len(fired), 1)
        self.assertEqual(fired[0]["id"], reminder_id)
        self.assertEqual(fired[0]["message"], "Due reminder")

        # Verify status changed to 'fired'
        reminders = list_reminders(user_id="test_user", status="fired")
        self.assertEqual(len(reminders), 1)

    def test_poll_ignores_future_reminders(self):
        future_time = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        schedule_reminder("Future reminder", future_time, user_id="test_user")

        fired = ReminderService.poll_and_fire()
        self.assertEqual(len(fired), 0)

        # Should still be pending
        pending = list_reminders(user_id="test_user", status="pending")
        self.assertEqual(len(pending), 1)

    def test_poll_does_not_refire(self):
        past_time = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        schedule_reminder("Fire once", past_time, user_id="test_user")

        # First poll fires it
        fired1 = ReminderService.poll_and_fire()
        self.assertEqual(len(fired1), 1)

        # Second poll should find nothing
        fired2 = ReminderService.poll_and_fire()
        self.assertEqual(len(fired2), 0)


class TestOverdueTaskPolling(unittest.TestCase):
    """Tests for overdue task notification polling."""

    def setUp(self):
        _reset_db()

    def test_poll_due_tasks(self):
        session = SessionLocal()
        import uuid
        task = Task(
            id=str(uuid.uuid4()),
            title="Overdue task",
            status="pending",
            priority="high",
            due_date=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        session.add(task)
        session.commit()
        session.close()

        notified = ReminderService.poll_due_tasks()
        self.assertEqual(len(notified), 1)
        self.assertEqual(notified[0]["title"], "Overdue task")

    def test_poll_ignores_completed_tasks(self):
        session = SessionLocal()
        import uuid
        task = Task(
            id=str(uuid.uuid4()),
            title="Done task",
            status="completed",
            priority="medium",
            due_date=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        session.add(task)
        session.commit()
        session.close()

        notified = ReminderService.poll_due_tasks()
        self.assertEqual(len(notified), 0)


class TestNotificationService(unittest.TestCase):
    """Tests for the notification abstraction."""

    def test_local_fallback_when_no_token(self):
        with patch("pa_agent.notifications.TELEGRAM_BOT_TOKEN", None):
            result = NotificationService.send_notification("Test message")
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["channel"], "local")

    @patch("pa_agent.notifications.requests.post")
    def test_telegram_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"ok": True}
        mock_post.return_value = mock_response

        with patch("pa_agent.notifications.TELEGRAM_BOT_TOKEN", "fake-token"), \
             patch("pa_agent.notifications.TELEGRAM_CHAT_ID", "12345"):
            result = NotificationService.send_notification("Hello Telegram")
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["channel"], "telegram")
            mock_post.assert_called_once()

    def test_send_reminder_notification(self):
        reminder = {"message": "Check email", "trigger_time": "2025-01-15T14:00:00+00:00"}
        result = NotificationService.send_reminder_notification(reminder)
        self.assertEqual(result["status"], "success")


class TestMorningBriefing(unittest.TestCase):
    """Tests for morning briefing generation and logging."""

    def setUp(self):
        _reset_db()

    def test_generate_morning_briefing(self):
        text = generate_morning_briefing()
        self.assertIn("Good Morning", text)

    def test_run_briefing_job_logs_to_db(self):
        text = run_morning_briefing_job(user_id="test_user", send_telegram=False)
        self.assertIn("Good Morning", text)

        # Verify briefing_logs entry
        session = SessionLocal()
        logs = session.query(BriefingLog).filter(BriefingLog.user_id == "test_user").all()
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].status, "generated")
        self.assertIn("Good Morning", logs[0].briefing_content)
        session.close()


class TestSchedulerLoop(unittest.TestCase):
    """Tests for the background scheduler thread lifecycle."""

    def test_start_and_stop(self):
        thread = start_scheduler_loop(interval_seconds=1)
        self.assertTrue(thread.is_alive())
        stop_scheduler_loop()
        thread.join(timeout=2.0)
        self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
