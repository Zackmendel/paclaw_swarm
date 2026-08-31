"""Unit tests for Phase 1 Orchestrator Skeleton."""

import unittest
from pa_agent.agent import agent, log_agent_event
from pa_agent.finance_agent import finance_agent
from pa_agent.research_agent import research_agent
from pa_agent.todo_agent import todo_agent


class TestPhase1Orchestrator(unittest.TestCase):

    def test_orchestrator_initialization(self):
        self.assertEqual(agent.name, "orchestrator")
        self.assertEqual(agent.model, "gemini-2.5-flash")

    def test_sub_agents_registered(self):
        sub_agent_names = [sub.name for sub in agent.sub_agents]
        self.assertIn("todo_agent", sub_agent_names)
        self.assertIn("research_agent", sub_agent_names)
        self.assertIn("finance_agent", sub_agent_names)

    def test_log_agent_event(self):
        run_id = log_agent_event("DELEGATION_TEST", {"target": "todo_agent"})
        self.assertIsNotNone(run_id)
        self.assertEqual(len(run_id), 36)  # Standard UUID string length


if __name__ == "__main__":
    unittest.main()
