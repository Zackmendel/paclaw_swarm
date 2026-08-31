"""Unit and Integration tests for Phase 13 Autonomous Event System."""

import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.autonomous_engine import (
    check_calendar_meeting_alerts,
    check_market_volatility_triggers,
    check_task_deadline_alerts,
    check_urgent_inbox_triggers,
    clear_autonomous_cache,
    evaluate_all_autonomous_triggers,
    generate_evening_review,
)
from pa_agent.db import Base, SessionLocal, Task, TaskPriority, TaskStatus, engine


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    clear_autonomous_cache()


class TestPhase13AutonomousEngine(unittest.TestCase):

    def setUp(self):
        _reset_db()

    @patch("pa_agent.autonomous_engine.send_notification")
    @patch("pa_agent.autonomous_engine.list_calendar_events")
    def test_calendar_meeting_alert_and_deduplication(self, mock_cal, mock_notify):
        mock_cal.return_value = {
            "status": "success",
            "events": [
                {
                    "id": "meeting_101",
                    "summary": "Executive Strategy Sync",
                    "start": "2026-08-31T18:30:00Z",
                }
            ],
        }

        # 1. First run: Should fire alert
        alerts = check_calendar_meeting_alerts(user_id="user_1")
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["summary"], "Executive Strategy Sync")
        mock_notify.assert_called_once()

        # 2. Second run: Should deduplicate and not re-fire
        alerts_2 = check_calendar_meeting_alerts(user_id="user_1")
        self.assertEqual(len(alerts_2), 0)

    @patch("pa_agent.autonomous_engine.send_notification")
    @patch("pa_agent.autonomous_engine.search_email")
    def test_urgent_email_trigger_and_task_creation(self, mock_email, mock_notify):
        mock_email.return_value = {
            "status": "success",
            "emails": [
                {
                    "id": "msg_urgent_1",
                    "sender": "cto@company.com",
                    "subject": "CRITICAL: Security Audit Sign-off Required ASAP",
                    "snippet": "Please review the attached penetration test and approve.",
                }
            ],
        }

        triggered = check_urgent_inbox_triggers(user_id="user_1")
        self.assertEqual(len(triggered), 1)
        created_task_id = triggered[0]["created_task_id"]

        # Verify task was created in database
        session = SessionLocal()
        task = session.query(Task).filter(Task.id == created_task_id).first()
        self.assertIsNotNone(task)
        self.assertIn("Action:", task.title)
        self.assertEqual(task.status, TaskStatus.PENDING)
        self.assertEqual(task.priority, TaskPriority.URGENT)
        session.close()

        mock_notify.assert_called_once()

    @patch("pa_agent.autonomous_engine.send_notification")
    def test_task_deadline_and_overdue_alerts(self, mock_notify):
        session = SessionLocal()
        now = datetime.now(timezone.utc)

        # 1. Overdue Task (due 2 hours ago)
        overdue_task = Task(
            id="t_overdue",
            title="Overdue Investor Update",
            status=TaskStatus.PENDING,
            priority=TaskPriority.HIGH,
            due_date=now - timedelta(hours=2),
        )
        # 2. Approaching Deadline (due in 45 mins)
        soon_task = Task(
            id="t_soon",
            title="Submit Conference Deck",
            status=TaskStatus.PENDING,
            priority=TaskPriority.URGENT,
            due_date=now + timedelta(minutes=45),
        )
        session.add_all([overdue_task, soon_task])
        session.commit()
        session.close()

        alerts = check_task_deadline_alerts(user_id="user_1")
        self.assertEqual(len(alerts), 2)
        alert_types = [a["type"] for a in alerts]
        self.assertIn("overdue", alert_types)
        self.assertIn("deadline_soon", alert_types)
        self.assertEqual(mock_notify.call_count, 2)

    @patch("pa_agent.autonomous_engine.send_notification")
    @patch("pa_agent.autonomous_engine.analyze_asset")
    @patch("pa_agent.autonomous_engine.manage_watchlist")
    def test_market_volatility_triggers(self, mock_watchlist, mock_analyze, mock_notify):
        mock_watchlist.return_value = {"status": "success", "symbols": ["NVDA", "BTC-USD"]}
        mock_analyze.side_effect = lambda sym, period="5d": {
            "status": "success",
            "symbol": sym,
            "current_price": 130.0 if sym == "NVDA" else 62000.0,
            "period_return_pct": 7.5 if sym == "NVDA" else 1.2,  # NVDA > 3%
            "formatted_market_cap": "$3.20T",
        }

        alerts = check_market_volatility_triggers(user_id="user_1", threshold_pct=3.0)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["symbol"], "NVDA")
        self.assertEqual(alerts[0]["return_pct"], 7.5)
        mock_notify.assert_called_once()

    @patch("pa_agent.autonomous_engine.send_notification")
    def test_generate_evening_review(self, mock_notify):
        session = SessionLocal()
        now = datetime.now(timezone.utc)

        # Completed task today
        t_done = Task(
            id="t_done_1",
            title="Deploy Phase 12 Travel Agent",
            status=TaskStatus.COMPLETED,
            completed_at=now,
        )
        # Pending task
        t_pend = Task(
            id="t_pend_1",
            title="Review Phase 14 Dashboard Architecture",
            status=TaskStatus.PENDING,
            priority=TaskPriority.HIGH,
        )
        session.add_all([t_done, t_pend])
        session.commit()
        session.close()

        review = generate_evening_review(user_id="user_1")
        self.assertIn("Daily Executive Review", review)
        self.assertIn("Completed Today (1)", review)
        self.assertIn("Carried Over / In Backlog (1)", review)
        mock_notify.assert_called_once()

    @patch("pa_agent.autonomous_engine.check_market_volatility_triggers")
    @patch("pa_agent.autonomous_engine.check_task_deadline_alerts")
    @patch("pa_agent.autonomous_engine.check_urgent_inbox_triggers")
    @patch("pa_agent.autonomous_engine.check_calendar_meeting_alerts")
    def test_evaluate_all_autonomous_triggers(self, mock_cal, mock_email, mock_deadlines, mock_mkt):
        mock_cal.return_value = [{"type": "calendar"}]
        mock_email.return_value = [{"type": "email"}]
        mock_deadlines.return_value = []
        mock_mkt.return_value = []

        res = evaluate_all_autonomous_triggers(user_id="user_1")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["total_alerts_fired"], 2)


if __name__ == "__main__":
    unittest.main()
