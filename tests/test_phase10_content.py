"""Unit and Integration tests for Phase 10 Content Creation Agent & Tools."""

import os
import unittest

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.content_agent import content_agent
from pa_agent.content_tools import (
    edit_content,
    fact_check_content,
    list_content_drafts,
    save_content_draft,
    write_linkedin_post,
    write_medium_article,
    write_x_thread,
)
from pa_agent.db import Approval, Base, ContentDraft, SessionLocal, engine


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase10ContentCreation(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_agent_initialization_and_registration(self):
        self.assertEqual(content_agent.name, "content_agent")
        self.assertEqual(len(content_agent.tools), 7)

        sub_agent_names = [sa.name for sa in orchestrator_agent.sub_agents]
        self.assertIn("content_agent", sub_agent_names)

    def test_write_linkedin_post(self):
        res = write_linkedin_post("Autonomous AI Agents", tone="thought_leadership")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["platform"], "linkedin")
        self.assertIn("Autonomous AI Agents", res["content"])
        self.assertIn("#AI", res["content"])
        self.assertIn("Key Takeaway", res["content"])

    def test_write_x_thread(self):
        res = write_x_thread("Multi-Agent Architecture", num_tweets=4)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["platform"], "x")
        self.assertEqual(res["tweet_count"], 4)
        self.assertIn("1/4", res["tweets"][0])
        self.assertIn("4/4", res["tweets"][3])
        self.assertIn("---", res["content"])

    def test_write_medium_article(self):
        res = write_medium_article("Personal AI Operating Systems", tone="informative")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["platform"], "medium")
        self.assertIn("# The Next Frontier of", res["content"])
        self.assertIn("## Introduction", res["content"])
        self.assertIn("## Conclusion", res["content"])
        self.assertGreater(res["word_count"], 50)

    def test_fact_check_content(self):
        # 1. Clean factual content
        good_text = "Modern AI agents use structured tool calling and API execution to complete multi-step tasks."
        res_good = fact_check_content(good_text)
        self.assertEqual(res_good["status"], "success")
        self.assertEqual(res_good["fact_check_status"], "verified")
        self.assertTrue(res_good["verified"])

        # 2. Hyperbolic content
        bad_text = "This new crypto trading agent is 100% guaranteed to produce zero risk profits."
        res_bad = fact_check_content(bad_text)
        self.assertEqual(res_bad["status"], "success")
        self.assertEqual(res_bad["fact_check_status"], "flagged")
        self.assertFalse(res_bad["verified"])

    def test_edit_content(self):
        original = "  This is an initial rough draft with extra spaces.  \n\n  Another line here.  "
        res = edit_content(original, instructions="Trim trailing whitespace and polish flow.")
        self.assertEqual(res["status"], "success")
        self.assertIn("This is an initial rough draft", res["content"])

    def test_save_content_draft_and_approval_workflow(self):
        linkedin_res = write_linkedin_post("State of AI Agents 2026")

        # 1. Save draft with approval request
        res_save = save_content_draft(
            platform="linkedin",
            topic="State of AI Agents 2026",
            content=linkedin_res["content"],
            title="LinkedIn Post: State of AI Agents",
            request_approval=True,
            user_id="creator_1",
        )
        self.assertEqual(res_save["status"], "success")
        self.assertEqual(res_save["draft"]["status"], "pending_approval")
        approval_id = res_save["draft"]["approval_id"]
        self.assertIsNotNone(approval_id)

        # 2. Verify in DB content_drafts table
        session = SessionLocal()
        draft = session.query(ContentDraft).filter(ContentDraft.id == res_save["draft"]["id"]).first()
        self.assertIsNotNone(draft)
        self.assertEqual(draft.platform, "linkedin")
        self.assertEqual(draft.topic, "State of AI Agents 2026")
        self.assertEqual(draft.status, "pending_approval")

        # 3. Verify linked in approvals table
        approval = session.query(Approval).filter(Approval.id == approval_id).first()
        self.assertIsNotNone(approval)
        self.assertEqual(approval.action_type, "publish_content")
        self.assertEqual(approval.payload["draft_id"], draft.id)
        session.close()

        # 4. Query list
        res_list = list_content_drafts(platform="linkedin", user_id="creator_1")
        self.assertEqual(res_list["status"], "success")
        self.assertEqual(res_list["count"], 1)
        self.assertEqual(res_list["drafts"][0]["platform"], "linkedin")


if __name__ == "__main__":
    unittest.main()
