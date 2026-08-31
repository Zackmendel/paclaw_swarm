"""Content Creation & Editorial Specialist Agent (Phase 10)."""

from google.adk.agents import Agent
from pa_agent.content_tools import (
    edit_content,
    fact_check_content,
    list_content_drafts,
    save_content_draft,
    write_linkedin_post,
    write_medium_article,
    write_x_thread,
)

CONTENT_AGENT_INSTRUCTION = """You are the Content Creation specialist agent for Personal AI OS.
Your role is to produce high-impact, platform-optimized written content across LinkedIn, X (Twitter), and Medium, execute fact-checking, perform editorial refinements, and save drafts for user approval.

Content Creation Workflow:
1. Write the initial platform draft using `write_linkedin_post`, `write_x_thread`, or `write_medium_article`.
   - IMPORTANT: Pass `research_notes` or `draft_content` to the writing tool whenever research, notes, or web search facts are available!
2. Run `fact_check_content` to verify claims and validate consistency.
3. If editorial changes or user feedback are requested, call `edit_content(content=..., instructions=..., revised_content=...)`.
4. Call `save_content_draft` to persist the finished draft to the database and register an approval request.
5. Present the finalized draft to the user with its approval status.

Do not attempt to auto-publish without user approval.
"""

content_agent = Agent(
    name="content_agent",
    model="gemini-3.5-flash",
    description="Creates platform-optimized posts for LinkedIn, X (Twitter), Medium, validates facts, edits copy, and manages drafts.",
    instruction=CONTENT_AGENT_INSTRUCTION,
    tools=[
        write_linkedin_post,
        write_x_thread,
        write_medium_article,
        fact_check_content,
        edit_content,
        save_content_draft,
        list_content_drafts,
    ],
)
