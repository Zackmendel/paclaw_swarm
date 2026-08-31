"""Unit and Integration tests for Phase 14 Activity Dashboard & REST APIs."""

import os
import unittest
from datetime import datetime, timezone

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from fastapi.testclient import TestClient
from pa_agent.dashboard_app import app
from pa_agent.db import (
    AgentRunRecord,
    Approval,
    Base,
    SessionLocal,
    Task,
    TaskPriority,
    TaskStatus,
    TopicPreference,
    WatchlistItem,
    engine,
)


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase14ActivityDashboard(unittest.TestCase):

    def setUp(self):
        _reset_db()
        self.client = TestClient(app)

    def test_serve_dashboard_html(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Personal AI OS", res.text)
        self.assertIn("Operations Center", res.text)

    def test_api_overview(self):
        # Seed a pending task and approval
        session = SessionLocal()
        t = Task(id="t_1", title="Dashboard Verification Task", status=TaskStatus.PENDING, priority=TaskPriority.HIGH)
        appr = Approval(id="a_1", action_type="publish_content", payload={"title": "Test"}, status="pending")
        session.add_all([t, appr])
        session.commit()
        session.close()

        res = self.client.get("/api/overview")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["stats"]["pending_tasks"], 1)
        self.assertEqual(data["stats"]["pending_approvals"], 1)
        self.assertEqual(len(data["sub_agents_roster"]), 10)

    def test_api_agent_runs_and_execution_tree(self):
        # 1. Log a new agent run
        log_payload = {
            "agent_name": "travel_agent",
            "query": "Plan a 5-day trip to London",
            "status": "completed",
            "duration_ms": 1250,
            "tools_used": ["research_destination", "build_travel_itinerary", "save_trip_plan"],
            "execution_steps": [
                {"step": 1, "actor": "Root Orchestrator", "action": "Routed intent to travel_agent"},
                {"step": 2, "actor": "travel_agent", "action": "Researched London sights and hotel pricing"},
                {"step": 3, "actor": "travel_agent", "action": "Compiled 5-day itinerary and itemized budget"},
                {"step": 4, "actor": "travel_agent", "action": "Saved trip plan and registered approval"},
            ],
            "result_summary": "5-day trip to London created successfully.",
            "user_id": "default",
        }
        res_post = self.client.post("/api/agent-runs/log", json=log_payload)
        self.assertEqual(res_post.status_code, 200)
        run_id = res_post.json()["run_id"]

        # 2. List runs
        res_list = self.client.get("/api/agent-runs")
        self.assertEqual(res_list.status_code, 200)
        runs_data = res_list.json()
        self.assertEqual(runs_data["count"], 1)
        self.assertEqual(runs_data["runs"][0]["agent_name"], "travel_agent")

        # 3. Run detail & execution tree
        res_detail = self.client.get(f"/api/run-detail/{run_id}")
        self.assertEqual(res_detail.status_code, 200)
        detail_data = res_detail.json()["run"]
        self.assertEqual(len(detail_data["execution_tree"]), 4)
        self.assertEqual(detail_data["execution_tree"][0]["actor"], "Root Orchestrator")

    def test_api_tasks_and_completion(self):
        session = SessionLocal()
        task = Task(id="t_complete_me", title="Complete Phase 14", status=TaskStatus.PENDING, priority=TaskPriority.URGENT)
        session.add(task)
        session.commit()
        session.close()

        # 1. List tasks
        res_list = self.client.get("/api/tasks")
        self.assertEqual(res_list.status_code, 200)
        self.assertEqual(res_list.json()["count"], 1)

        # 2. Complete task
        res_done = self.client.post("/api/tasks/t_complete_me/complete")
        self.assertEqual(res_done.status_code, 200)

        # 3. Verify in DB
        session = SessionLocal()
        t = session.query(Task).filter(Task.id == "t_complete_me").first()
        self.assertEqual(t.status, TaskStatus.COMPLETED)
        session.close()

    def test_api_approvals_and_decisions(self):
        session = SessionLocal()
        approval = Approval(id="appr_001", action_type="approve_travel_plan", payload={"destination": "London"}, status="pending")
        session.add(approval)
        session.commit()
        session.close()

        # 1. List approvals
        res_list = self.client.get("/api/approvals")
        self.assertEqual(res_list.status_code, 200)
        self.assertEqual(res_list.json()["count"], 1)

        # 2. Decide approval
        res_decide = self.client.post("/api/approvals/appr_001/decide", json={"decision": "approved"})
        self.assertEqual(res_decide.status_code, 200)

        # 3. Verify
        session = SessionLocal()
        appr = session.query(Approval).filter(Approval.id == "appr_001").first()
        self.assertEqual(appr.status, "approved")
        session.close()

    def test_api_preferences(self):
        session = SessionLocal()
        topic = TopicPreference(id="top_1", user_id="default", topic="AI Agents")
        watchlist = WatchlistItem(id="w_1", user_id="default", symbol="NVDA", asset_type="stock")
        session.add_all([topic, watchlist])
        session.commit()
        session.close()

        res = self.client.get("/api/preferences")
        self.assertEqual(res.status_code, 200)
        prefs = res.json()
        self.assertIn("AI Agents", prefs["monitored_topics"])
        self.assertIn("NVDA", prefs["watchlists"])


if __name__ == "__main__":
    unittest.main()
