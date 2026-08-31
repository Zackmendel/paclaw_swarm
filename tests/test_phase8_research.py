"""Unit and Integration tests for Phase 8 Research & News Agents."""

import os
import unittest
from unittest.mock import MagicMock, patch

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.db import Base, ResearchReport, SessionLocal, TopicPreference, engine
from pa_agent.news_agent import news_agent
from pa_agent.research_agent import research_agent
from pa_agent.research_tools import (
    fetch_webpage_content,
    generate_daily_news_digest,
    get_research_reports,
    manage_topic_preferences,
    save_research_report,
    search_web,
)


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase8ResearchAndNews(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_agent_initialization_and_registration(self):
        self.assertEqual(research_agent.name, "research_agent")
        self.assertEqual(len(research_agent.tools), 4)

        self.assertEqual(news_agent.name, "news_agent")
        self.assertEqual(len(news_agent.tools), 3)

        sub_agent_names = [sa.name for sa in orchestrator_agent.sub_agents]
        self.assertIn("research_agent", sub_agent_names)
        self.assertIn("news_agent", sub_agent_names)

    @patch("pa_agent.research_tools.httpx.Client")
    def test_search_web_mocked(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value.__enter__.return_value = mock_client
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = """
        <html>
            <div class="web-result">
                <a class="result__a" href="https://example.com/ai-agents">Top AI Agents Overview</a>
                <a class="result__snippet">Autonomous AI agents are transforming productivity in 2026.</a>
            </div>
        </html>
        """
        mock_client.get.return_value = mock_resp

        res = search_web("AI agents developments")
        self.assertEqual(res["status"], "success")
        self.assertGreaterEqual(res["count"], 1)
        self.assertIn("Top AI Agents Overview", res["results"][0]["title"])
        self.assertEqual(res["results"][0]["url"], "https://example.com/ai-agents")

    @patch("pa_agent.research_tools.httpx.Client")
    def test_fetch_webpage_content_mocked(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value.__enter__.return_value = mock_client
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = """
        <html>
            <head><title>AI Breakthroughs 2026</title></head>
            <body>
                <nav>Menu navigation</nav>
                <p>Researchers have introduced autonomous multi-agent coordination architectures.</p>
                <p>These agents can self-orchestrate complex workflows across APIs.</p>
                <footer>Copyright 2026</footer>
            </body>
        </html>
        """
        mock_client.get.return_value = mock_resp

        res = fetch_webpage_content("https://example.com/article")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["title"], "AI Breakthroughs 2026")
        self.assertIn("autonomous multi-agent coordination", res["content"])
        self.assertNotIn("Menu navigation", res["content"])
        self.assertNotIn("Copyright", res["content"])

    def test_save_and_get_research_report(self):
        sources = [
            {
                "title": "Google DeepMind Agentic Systems Paper",
                "url": "https://deepmind.google/research/agents",
                "snippet": "Analysis of multi-agent architectures and tool delegation.",
            }
        ]
        content_md = (
            "# State of AI Agents 2026\n\n"
            "## Executive Summary\n"
            "AI agents have evolved from single prompt-response LLMs to multi-step reasoning systems.\n\n"
            "## Sources\n"
            "- [DeepMind Agents](https://deepmind.google/research/agents)\n"
        )

        # 1. Save report
        res_save = save_research_report(
            topic="Latest developments in AI agents",
            content=content_md,
            sources=sources,
            user_id="test_researcher",
        )
        self.assertEqual(res_save["status"], "success")
        self.assertEqual(res_save["report"]["topic"], "Latest developments in AI agents")
        self.assertEqual(res_save["report"]["source_count"], 1)

        # 2. Query reports
        res_query = get_research_reports(topic="AI agents", user_id="test_researcher")
        self.assertEqual(res_query["status"], "success")
        self.assertEqual(res_query["count"], 1)
        self.assertEqual(res_query["reports"][0]["topic"], "Latest developments in AI agents")
        self.assertEqual(len(res_query["reports"][0]["sources"]), 1)
        self.assertEqual(
            res_query["reports"][0]["sources"][0]["title"],
            "Google DeepMind Agentic Systems Paper",
        )

    def test_manage_topic_preferences_workflow(self):
        # 1. Initial list (defaults)
        res_list = manage_topic_preferences(action="list", user_id="user_news")
        self.assertEqual(res_list["status"], "success")
        self.assertGreaterEqual(res_list["count"], 1)

        # 2. Add custom topic
        res_add = manage_topic_preferences(action="add", topic="Autonomous Drones", user_id="user_news")
        self.assertEqual(res_add["status"], "success")

        # 3. Verify in list
        res_list2 = manage_topic_preferences(action="list", user_id="user_news")
        self.assertIn("Autonomous Drones", res_list2["topics"])

        # 4. Remove topic
        res_remove = manage_topic_preferences(action="remove", topic="Autonomous Drones", user_id="user_news")
        self.assertEqual(res_remove["status"], "success")

        # 5. Verify removed
        res_list3 = manage_topic_preferences(action="list", user_id="user_news")
        self.assertNotIn("Autonomous Drones", res_list3["topics"])

    @patch("pa_agent.research_tools.search_web")
    def test_generate_daily_news_digest_mocked(self, mock_search):
        mock_search.return_value = {
            "status": "success",
            "results": [
                {
                    "title": "Quantum Computing Milestone Achieved",
                    "url": "https://tech.example.com/quantum",
                    "snippet": "New logical qubits demonstrated with fault tolerance.",
                }
            ],
        }

        res = generate_daily_news_digest(user_id="digest_user")
        self.assertEqual(res["status"], "success")
        self.assertIn("Daily Intelligence & News Digest", res["digest"])
        self.assertIn("Quantum Computing Milestone Achieved", res["digest"])
        self.assertGreater(res["sources_count"], 0)


if __name__ == "__main__":
    unittest.main()
