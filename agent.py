"""Root Orchestrator Agent for Personal AI OS (Phase 1)."""

import logging
import uuid
from google.adk.agents import Agent
from pa_agent.analytics_agent import analytics_agent
from pa_agent.content_agent import content_agent
from pa_agent.finance_agent import finance_agent
from pa_agent.market_agent import market_agent
from pa_agent.news_agent import news_agent
from pa_agent.research_agent import research_agent
from pa_agent.scheduler_agent import scheduler_agent
from pa_agent.todo_agent import todo_agent
from pa_agent.travel_agent import travel_agent
from pa_agent.workspace_agent import workspace_agent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("orchestrator")


def log_agent_event(event_type: str, details: dict):
    """Log structured agent events with a unique run ID."""
    run_id = str(uuid.uuid4())
    logger.info(f"[RUN:{run_id}] [EVENT:{event_type}] {details}")
    return run_id


ORCHESTRATOR_INSTRUCTION = """You are the Orchestrator for Personal AI OS.
Your primary role is to act as the central intelligence router for user queries:
1. Classify user intent:
   - Tasks / To-dos -> todo_agent
   - Travel Planning / Trips / Flights / Hotels / Itineraries -> travel_agent
   - Business Analytics / CSV analysis / Revenue / Sales metrics -> analytics_agent
   - Content Creation / LinkedIn / X Threads / Medium / Blog Posts -> content_agent
   - Deep Research / Investigation / Information -> research_agent
   - Daily News / Headlines / Topic monitoring -> news_agent
   - Finances / Expenses / Income -> finance_agent
   - Stocks / Cryptocurrencies / Markets / Watchlists -> market_agent
   - Reminders / Scheduling / "Remind me" -> scheduler_agent
   - Emails / Google Calendar / Meetings / Google Drive / Workspace -> workspace_agent
   - General query -> Answer directly
2. Delegate specialized requests to the appropriate sub-agent.
3. Maintain user session context and report structured responses back to the user.
"""

agent = Agent(
    name="orchestrator",
    model="gemini-3.5-flash",
    description="Main Personal AI OS Orchestrator Agent.",
    instruction=ORCHESTRATOR_INSTRUCTION,
    sub_agents=[
        todo_agent,
        travel_agent,
        analytics_agent,
        content_agent,
        research_agent,
        news_agent,
        finance_agent,
        market_agent,
        scheduler_agent,
        workspace_agent,
    ],
)

root_agent = agent
