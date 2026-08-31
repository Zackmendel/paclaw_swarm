"""Unit and Integration tests for Phase 6 Morning Briefing Synthesizer."""

import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.briefing import (
    check_and_run_daily_briefing,
    generate_morning_briefing,
    run_morning_briefing_job,
)
from pa_agent.db import Base, BriefingLog, Project, SessionLocal, Task, engine


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase6MorningBriefing(unittest.TestCase):

    def setUp(self):
        _reset_db()

    @patch("pa_agent.briefing.list_calendar_events")
    @patch("pa_agent.briefing.search_email")
    def test_generate_morning_briefing_full_synthesis(self, mock_search_email, mock_list_cal):
        # 1. Mock Calendar events
        mock_list_cal.return_value = {
            "status": "success",
            "events": [
                {
                    "id": "cal_1",
                    "summary": "Q3 Executive Roadmap Review",
                    "start": "2026-08-31T09:00:00Z",
                    "end": "2026-08-31T10:00:00Z",
                },
                {
                    "id": "cal_2",
                    "summary": "1:1 Sync with Tech Lead",
                    "start": "2026-08-31T14:30:00Z",
                    "end": "2026-08-31T15:00:00Z",
                },
            ],
        }

        # 2. Mock Unread Emails
        mock_search_email.return_value = {
            "status": "success",
            "messages": [
                {
                    "id": "email_1",
                    "from": "Alex Rivers <alex@partner.com>",
                    "subject": "Urgent: Updated Partnership Terms",
                }
            ],
        }

        # 3. Seed DB with Tasks, Overdue Deadlines, and Projects
        session = SessionLocal()
        # Active Project
        project = Project(id=str(uuid.uuid4()), name="Personal AI OS Hackathon", status="active")
        session.add(project)

        # Overdue Task
        overdue_task = Task(
            id=str(uuid.uuid4()),
            title="Submit Q2 Financial Report",
            status="pending",
            priority="urgent",
            due_date=datetime.now(timezone.utc) - timedelta(days=2),
        )
        session.add(overdue_task)

        # Priority Pending Task
        priority_task = Task(
            id=str(uuid.uuid4()),
            title="Deploy Phase 6 to staging",
            status="pending",
            priority="high",
            due_date=datetime.now(timezone.utc) + timedelta(hours=4),
        )
        session.add(priority_task)
        session.commit()
        session.close()

        # 4. Generate Briefing
        briefing = generate_morning_briefing(user_id="tg_5366695844")

        # Verify all sections are synthesized
        self.assertIn("Executive Morning Briefing", briefing)
        self.assertIn("Today's Schedule & Meetings", briefing)
        self.assertIn("Q3 Executive Roadmap Review", briefing)
        self.assertIn("1:1 Sync with Tech Lead", briefing)
        self.assertIn("Overdue Deadlines", briefing)
        self.assertIn("Submit Q2 Financial Report", briefing)
        self.assertIn("Key Focus Tasks", briefing)
        self.assertIn("Deploy Phase 6 to staging", briefing)
        self.assertIn("Important Unread Emails", briefing)
        self.assertIn("Urgent: Updated Partnership Terms", briefing)
        self.assertIn("Active Projects", briefing)
        self.assertIn("Personal AI OS Hackathon", briefing)

    def test_run_morning_briefing_job_logging(self):
        briefing = run_morning_briefing_job(user_id="tg_5366695844", send_telegram=False)
        self.assertIn("Executive Morning Briefing", briefing)

        # Verify DB log entry
        session = SessionLocal()
        logs = session.query(BriefingLog).filter(BriefingLog.user_id == "tg_5366695844").all()
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].status, "generated")
        self.assertIn("Executive Morning Briefing", logs[0].briefing_content)
        session.close()

    def test_check_and_run_daily_briefing_scheduler(self):
        # 1. Hour gate test: Target 23:00 UTC when current hour is earlier -> None
        res_early = check_and_run_daily_briefing(user_id="test_user", target_hour_utc=23)
        # If current UTC hour is less than 23, returns None
        now_hour = datetime.now(timezone.utc).hour
        if now_hour < 23:
            self.assertIsNone(res_early)

        # 2. Trigger test: Target hour 0 -> triggers delivery
        res_deliver = check_and_run_daily_briefing(user_id="test_user", target_hour_utc=0)
        self.assertIsNotNone(res_deliver)
        self.assertIn("Executive Morning Briefing", res_deliver)

        # 3. Deduplication test: Calling again today -> returns None
        res_duplicate = check_and_run_daily_briefing(user_id="test_user", target_hour_utc=0)
        self.assertIsNone(res_duplicate)

    @patch("pa_agent.briefing.list_calendar_events")
    @patch("pa_agent.briefing.search_email")
    def test_briefing_clean_state_handling(self, mock_search_email, mock_list_cal):
        mock_list_cal.return_value = {"status": "success", "events": []}
        mock_search_email.return_value = {"status": "success", "messages": []}

        briefing = generate_morning_briefing(user_id="empty_user")
        self.assertIn("Clean focus time", briefing)
        self.assertIn("No pending tasks", briefing)


if __name__ == "__main__":
    unittest.main()
