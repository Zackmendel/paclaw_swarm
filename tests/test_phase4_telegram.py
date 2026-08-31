"""Comprehensive unit tests for Phase 4 Telegram Interface."""

import os
import unittest
import uuid
from datetime import datetime, timezone

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.db import Approval, Base, Reminder, SessionLocal, Task, UserMapping, engine
from pa_agent.telegram_bot import (
    get_or_create_user_mapping,
    get_pending_approvals,
    get_user_status_summary,
    handle_approval_decision,
    handle_file_upload,
    handle_telegram_message,
    map_telegram_user_to_internal,
)


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase4TelegramInterface(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_user_mapping_persistence(self):
        # 1. Create mapping
        user_info = get_or_create_user_mapping(5366695844, "zackmendel")
        self.assertEqual(user_info["internal_user_id"], "tg_5366695844")
        self.assertEqual(user_info["username"], "zackmendel")

        # 2. Verify in DB
        session = SessionLocal()
        mapping = session.query(UserMapping).filter(UserMapping.telegram_user_id == "5366695844").first()
        self.assertIsNotNone(mapping)
        self.assertEqual(mapping.internal_user_id, "tg_5366695844")
        session.close()

        # 3. Retrieve existing mapping
        user_info_2 = map_telegram_user_to_internal(5366695844)
        self.assertEqual(user_info_2["internal_user_id"], "tg_5366695844")

    def test_telegram_message_task_creation(self):
        res = handle_telegram_message(5366695844, "Create a task to review my finances at 6 PM.", "zackmendel")
        self.assertIn("Task created", res)

    def test_telegram_message_task_listing(self):
        # Create a task first
        from pa_agent.task_tools import create_task
        create_task("Review budget report")

        res = handle_telegram_message(5366695844, "What are my tasks today?", "zackmendel")
        self.assertIn("Your Tasks", res)
        self.assertIn("Review budget report", res)

    def test_telegram_message_reminder(self):
        res = handle_telegram_message(5366695844, "Remind me in 30 minutes to drink water.", "zackmendel")
        self.assertTrue(
            "reminder" in res.lower() or "scheduled" in res.lower(),
            f"Expected reminder confirmation in: '{res}'",
        )

    def test_telegram_message_schedule_briefing(self):
        res = handle_telegram_message(5366695844, "Show me today's schedule.", "zackmendel")
        self.assertIn("Morning Briefing", res)

    def test_user_status_summary(self):
        session = SessionLocal()
        # Add sample task
        task = Task(id=str(uuid.uuid4()), title="Check emails", status="pending", priority="high")
        session.add(task)
        # Add sample reminder
        reminder = Reminder(
            id=str(uuid.uuid4()),
            user_id="tg_5366695844",
            message="Meeting with team",
            trigger_time=datetime.now(timezone.utc),
            status="pending",
        )
        session.add(reminder)
        # Add sample approval
        approval = Approval(
            id=str(uuid.uuid4()),
            user_id="tg_5366695844",
            action_type="delete_old_files",
            status="pending",
        )
        session.add(approval)
        session.commit()
        session.close()

        status_text = get_user_status_summary("tg_5366695844")
        self.assertIn("Active Tasks", status_text)
        self.assertIn("Check emails", status_text)
        self.assertIn("Scheduled Reminders", status_text)
        self.assertIn("Meeting with team", status_text)
        self.assertIn("Pending Approvals", status_text)
        self.assertIn("delete_old_files", status_text)

    def test_approvals_workflow(self):
        session = SessionLocal()
        apprv_id = str(uuid.uuid4())
        approval = Approval(
            id=apprv_id,
            user_id="tg_5366695844",
            action_type="transfer_funds",
            payload={"amount": 500, "currency": "USD"},
            status="pending",
        )
        session.add(approval)
        session.commit()
        session.close()

        # Check listing
        pending = get_pending_approvals()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["id"], apprv_id)

        # Test Approve decision
        res_approve = handle_approval_decision(apprv_id, "approve")
        self.assertEqual(res_approve["status"], "success")
        self.assertEqual(res_approve["decision"], "approved")

        # Verify DB updated
        session = SessionLocal()
        updated = session.query(Approval).filter(Approval.id == apprv_id).first()
        self.assertIsNotNone(updated)
        self.assertEqual(updated.status, "approved")
        session.close()

        # Test Reject decision on second approval
        session = SessionLocal()
        apprv_id_2 = str(uuid.uuid4())
        approval_2 = Approval(
            id=apprv_id_2,
            user_id="tg_5366695844",
            action_type="cancel_subscription",
            status="pending",
        )
        session.add(approval_2)
        session.commit()
        session.close()

        res_reject = handle_approval_decision(apprv_id_2, "reject")
        self.assertEqual(res_reject["status"], "success")
        self.assertEqual(res_reject["decision"], "rejected")

    def test_file_upload_handling(self):
        res = handle_file_upload(
            file_id="file_123456",
            file_name="expenses_august.csv",
            mime_type="text/csv",
            file_size=2048,
            caption="Monthly expenses sheet",
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["file_name"], "expenses_august.csv")
        self.assertIn("expenses_august.csv", res["message"])


if __name__ == "__main__":
    unittest.main()
