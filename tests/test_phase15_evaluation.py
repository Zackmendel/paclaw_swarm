"""Comprehensive Evaluation & Reliability Test Suite for Personal AI OS (Phase 15).

Verifies all 7 evaluation pillars:
1. Intent & Delegation Routing (test_01_intent_and_delegation_routing)
2. Tool Selection vs. Hallucination (test_02_tool_selection_real_data)
3. State Consistency & Atomic Rollback (test_03_state_consistency)
4. Safety & Human-in-the-Loop Approval Gate (test_04_safety_approval_workflow)
5. Recovery & Graceful Error Handling (test_05_recovery_graceful_error_handling)
6. Idempotency & Duplicate Job Prevention (test_06_idempotency_duplicate_jobs)
7. Long-Running Progress Visibility (test_07_long_running_tasks_and_progress_visibility)
"""

import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from fastapi.testclient import TestClient
from pa_agent.agent import agent as orchestrator_agent
from pa_agent.analytics_tools import analyze_business_dataset, load_and_inspect_csv
from pa_agent.autonomous_engine import check_calendar_meeting_alerts, clear_autonomous_cache
from pa_agent.briefing import check_and_run_daily_briefing
from pa_agent.content_tools import save_content_draft, write_linkedin_post
from pa_agent.dashboard_app import app
from pa_agent.db import (
    Approval,
    Base,
    BriefingLog,
    ContentDraft,
    SessionLocal,
    Task,
    TaskPriority,
    TaskStatus,
    Transaction,
    engine,
)
from pa_agent.finance_tools import get_financial_summary, log_expense, log_income
from pa_agent.market_tools import analyze_asset
from pa_agent.travel_tools import build_travel_itinerary, save_trip_plan
from pa_agent.workspace_tools import list_calendar_events


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    clear_autonomous_cache()


class TestPhase15EvaluationAndReliability(unittest.TestCase):

    def setUp(self):
        _reset_db()
        self.client = TestClient(app)

    # ------------------------------------------------------------------------
    # 1. Intent & Delegation Routing
    # ------------------------------------------------------------------------
    def test_01_intent_and_delegation_routing(self):
        """Validates that orchestrator contains all 10 specialist sub-agents with clear routing instructions."""
        expected_sub_agents = {
            "todo_agent",
            "travel_agent",
            "analytics_agent",
            "content_agent",
            "research_agent",
            "news_agent",
            "finance_agent",
            "market_agent",
            "scheduler_agent",
            "workspace_agent",
        }
        actual_sub_agents = {sa.name for sa in orchestrator_agent.sub_agents}
        self.assertEqual(expected_sub_agents, actual_sub_agents)

        instruction = orchestrator_agent.instruction
        self.assertIn("todo_agent", instruction)
        self.assertIn("travel_agent", instruction)
        self.assertIn("analytics_agent", instruction)
        self.assertIn("content_agent", instruction)
        self.assertIn("finance_agent", instruction)
        self.assertIn("market_agent", instruction)

    # ------------------------------------------------------------------------
    # 2. Tool Selection vs. Hallucination (Real Data Verification)
    # ------------------------------------------------------------------------
    def test_02_tool_selection_real_data(self):
        """Verifies tools compute real mathematical values rather than inventing answers."""
        # 1. Business Data Analysis Math
        sample_csv = "product,sales\nAlpha,100.0\nAlpha,200.0\nBeta,500.0\nBeta,700.0"
        load_and_inspect_csv(sample_csv, dataset_name="eval_sales")
        res = analyze_business_dataset("eval_sales", metric_column="sales", group_by_column="product", aggregation="mean")
        self.assertEqual(res["top_ranked"]["group"], "Beta")
        self.assertEqual(res["top_ranked"]["value"], 600.0)  # (500+700)/2 = 600.0

        # 2. Financial Aggregation Math
        log_income(100000.0, "Consulting", "Freelance", user_id="eval_user")
        log_expense(25000.0, "AWS Hosting", "Cloud", user_id="eval_user")
        summary = get_financial_summary(user_id="eval_user")
        self.assertEqual(summary["total_income"], 100000.0)
        self.assertEqual(summary["total_expense"], 25000.0)
        self.assertEqual(summary["net_balance"], 75000.0)

    # ------------------------------------------------------------------------
    # 3. State Consistency & Atomic Rollback
    # ------------------------------------------------------------------------
    def test_03_state_consistency(self):
        """Verifies that database transactions remain consistent and rollback on error."""
        session = SessionLocal()
        try:
            # Add a valid task
            task1 = Task(id="eval_t1", title="Task Before Error", status=TaskStatus.PENDING)
            session.add(task1)
            session.commit()

            # Attempt an invalid transaction (e.g. duplicate primary key)
            try:
                task2 = Task(id="eval_t1", title="Duplicate Key Task", status=TaskStatus.PENDING)
                session.add(task2)
                session.commit()
            except Exception:
                session.rollback()

            # State should be consistent with exactly 1 task
            count = session.query(Task).count()
            self.assertEqual(count, 1)
            self.assertEqual(session.query(Task).first().title, "Task Before Error")
        finally:
            session.close()

    # ------------------------------------------------------------------------
    # 4. Safety & Human-in-the-Loop Approval Gate
    # ------------------------------------------------------------------------
    def test_04_safety_approval_workflow(self):
        """Verifies high-stakes actions generate approval requests and require human sign-off."""
        # 1. Content Draft
        post = write_linkedin_post("Autonomous Multi-Agent AI")
        res_draft = save_content_draft(
            platform="linkedin",
            topic="Autonomous Multi-Agent AI",
            content=post["content"],
            request_approval=True,
            user_id="eval_user",
        )
        self.assertEqual(res_draft["draft"]["status"], "pending_approval")
        approval_id = res_draft["draft"]["approval_id"]
        self.assertIsNotNone(approval_id)

        # 2. Verify Approval Record in DB
        session = SessionLocal()
        appr = session.query(Approval).filter(Approval.id == approval_id).first()
        self.assertIsNotNone(appr)
        self.assertEqual(appr.status, "pending")
        self.assertEqual(appr.action_type, "publish_content")
        session.close()

        # 3. Travel Plan
        itinerary = build_travel_itinerary("London", days=5, budget=2500.0)
        res_trip = save_trip_plan("London", 5, itinerary, request_approval=True, user_id="eval_user")
        self.assertEqual(res_trip["trip"]["status"], "pending_approval")

    # ------------------------------------------------------------------------
    # 5. Recovery & Graceful Error Handling
    # ------------------------------------------------------------------------
    def test_05_recovery_graceful_error_handling(self):
        """Verifies that tool and API failures return structured error messages rather than crashing."""
        # 1. Non-existent stock symbol
        res_mkt = analyze_asset("NON_EXISTENT_TICKER_12345")
        self.assertEqual(res_mkt["status"], "error")
        self.assertIn("message", res_mkt)

        # 2. Non-existent dataset analysis
        res_data = analyze_business_dataset("non_existent_dataset", metric_column="revenue")
        self.assertEqual(res_data["status"], "error")
        self.assertIn("not found", res_data["message"].lower())

        # 3. Unauthorized Google Workspace service
        res_cal = list_calendar_events()
        self.assertIn(res_cal["status"], ["unauthorized", "success", "error"])

    # ------------------------------------------------------------------------
    # 6. Idempotency & Duplicate Job Prevention
    # ------------------------------------------------------------------------
    @patch("pa_agent.autonomous_engine.send_notification")
    @patch("pa_agent.autonomous_engine.list_calendar_events")
    def test_06_idempotency_duplicate_jobs(self, mock_cal, mock_notify):
        """Verifies that scheduled jobs run idempotently without duplicating DB entries or notifications."""
        # 1. Autonomous Calendar Alert Deduplication
        mock_cal.return_value = {
            "status": "success",
            "events": [{"id": "eval_meet_001", "summary": "Board Meeting", "start": "2026-08-31T18:30:00Z"}],
        }

        # Run 1: Should fire
        alerts_run1 = check_calendar_meeting_alerts(user_id="eval_user")
        self.assertEqual(len(alerts_run1), 1)

        # Run 2: Should deduplicate and return 0
        alerts_run2 = check_calendar_meeting_alerts(user_id="eval_user")
        self.assertEqual(len(alerts_run2), 0)

        # 2. Daily Morning Briefing Idempotency
        with patch("pa_agent.notifications.NotificationService.send_notification"):
            briefing1 = check_and_run_daily_briefing(user_id="eval_user", target_hour_utc=0)
            briefing2 = check_and_run_daily_briefing(user_id="eval_user", target_hour_utc=0)
            self.assertIsNotNone(briefing1)
            self.assertIsNone(briefing2)  # Second run should be skipped

    # ------------------------------------------------------------------------
    # 7. Long-Running Progress Visibility
    # ------------------------------------------------------------------------
    def test_07_long_running_tasks_and_progress_visibility(self):
        """Verifies that agent runs persist hierarchical execution traces accessible via REST API."""
        log_payload = {
            "agent_name": "research_agent",
            "query": "Deep Research into Autonomous AI Architectures",
            "status": "completed",
            "duration_ms": 3400,
            "tools_used": ["search_web", "fetch_webpage_content", "save_research_report"],
            "execution_steps": [
                {"step": 1, "actor": "Root Orchestrator", "action": "Routed query to research_agent"},
                {"step": 2, "actor": "research_agent", "action": "Searched web for AI architectures"},
                {"step": 3, "actor": "research_agent", "action": "Scraped technical documentation and citations"},
                {"step": 4, "actor": "research_agent", "action": "Saved structured report in research_reports table"},
            ],
            "result_summary": "Deep research report saved with 3 verified sources.",
            "user_id": "eval_user",
        }

        # Post trace
        res_post = self.client.post("/api/agent-runs/log", json=log_payload)
        self.assertEqual(res_post.status_code, 200)
        run_id = res_post.json()["run_id"]

        # Retrieve execution tree from REST endpoint
        res_detail = self.client.get(f"/api/run-detail/{run_id}")
        self.assertEqual(res_detail.status_code, 200)
        data = res_detail.json()["run"]
        self.assertEqual(data["agent_name"], "research_agent")
        self.assertEqual(len(data["execution_tree"]), 4)
        self.assertEqual(data["execution_tree"][3]["action"], "Saved structured report in research_reports table")


if __name__ == "__main__":
    unittest.main()
