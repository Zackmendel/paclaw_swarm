"""Tests for Phase 0 ADK Agent bootstrap."""

import unittest
from pa_agent.agent import agent


class TestPhase0Bootstrap(unittest.TestCase):

    def test_agent_initialization(self):
        self.assertIn(agent.name, ["orchestrator", "personal_assistant"])
        self.assertEqual(agent.model, "gemini-3.5-flash")


if __name__ == "__main__":
    unittest.main()
