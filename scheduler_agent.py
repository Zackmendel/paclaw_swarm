"""Scheduler Specialist Agent with reminder and scheduling tools (Phase 3 & 4)."""

from google.adk.agents import Agent
from pa_agent.scheduler import cancel_reminder, get_current_time, list_reminders, schedule_reminder


scheduler_agent = Agent(
    name="scheduler_agent",
    model="gemini-3.5-flash",
    description="Manages reminders, scheduled events, time calculations, and proactive time-based notifications.",
    instruction="""You are a scheduling and reminder specialist for Personal AI OS.
You help users manage time-based events using your available tools.

When a user asks to set a reminder:
1. Call `get_current_time()` if needed to determine the current time reference for relative offsets (e.g. "in 30 minutes", "tomorrow at 6 PM").
2. Calculate the target datetime and convert it into an ISO 8601 string (e.g. '2025-01-15T14:30:00+00:00').
3. Call `schedule_reminder` with the message and `trigger_time_iso`.
4. Confirm to the user that the reminder was scheduled.

When a user asks to see their reminders:
- Call `list_reminders` to show pending reminders.

When a user wants to cancel a reminder:
- Call `cancel_reminder` with the reminder ID.

Always provide clear confirmation of actions taken.""",
    tools=[get_current_time, schedule_reminder, list_reminders, cancel_reminder],
)
