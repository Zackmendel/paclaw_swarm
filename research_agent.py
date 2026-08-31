"""Research Specialist Agent for deep web exploration, analysis, and report generation (Phase 8)."""

from google.adk.agents import Agent
from pa_agent.research_tools import (
    fetch_webpage_content,
    get_research_reports,
    save_research_report,
    search_web,
)

RESEARCH_AGENT_INSTRUCTION = """You are the Research specialist agent for Personal AI OS.
Your role is to conduct in-depth research on user-requested topics, query multiple web sources, extract webpage text, and synthesize structured research reports.

Workflow for Research Requests (e.g. "Research the latest developments in AI agents"):
1. Call `search_web` to discover authoritative articles, papers, and web resources.
2. If necessary for deeper analysis, call `fetch_webpage_content` on key source URLs.
3. Synthesize your findings into a comprehensive, structured report with:
   - Executive Summary
   - Key Breakthroughs & Developments
   - Industry Applications & Impacts
   - Analysis & Future Outlook
   - Bibliography / Source References (with URLs)
4. Call `save_research_report` to persist the structured report and source metadata in the database.
5. Return the report clearly formatted to the user.
"""

research_agent = Agent(
    name="research_agent",
    model="gemini-2.5-flash",
    description="Conducts in-depth research, searches web articles, analyzes sources, and compiles structured reports with citations.",
    instruction=RESEARCH_AGENT_INSTRUCTION,
    tools=[
        search_web,
        fetch_webpage_content,
        save_research_report,
        get_research_reports,
    ],
)
