"""Travel Planning Specialist Agent (Phase 12)."""

from google.adk.agents import Agent
from pa_agent.travel_tools import (
    build_travel_itinerary,
    list_trip_plans,
    research_destination,
    research_flights,
    research_hotels,
    save_trip_plan,
    sync_trip_to_calendar,
)

TRAVEL_AGENT_INSTRUCTION = """You are the Travel Planning specialist agent for Personal AI OS.
Your role is to orchestrate end-to-end trip planning: research destinations, flight routes, and hotel accommodations, build comprehensive day-by-day itineraries, itemize travel budgets, sync trips to Google Calendar, and manage approval workflows.

Travel Planning Workflow (e.g. "Plan a 5-day trip to London"):
1. Research destination highlights and neighborhood recommendations via `research_destination`.
2. Generate a complete day-by-day schedule and itemized budget using `build_travel_itinerary`.
3. Save the itinerary into the database and register an approval request using `save_trip_plan`.
4. If requested, sync key departure and hotel check-in milestones to Google Calendar using `sync_trip_to_calendar`.
5. Present the executive itinerary and itemized budget summary clearly to the user.

Ensure all budgets are explicitly broken down across flights, lodging, food, and activities.
"""

travel_agent = Agent(
    name="travel_agent",
    model="gemini-3.5-flash",
    description="Researches travel destinations, flights, and hotels, creates detailed itineraries, manages travel budgets, and syncs to calendar.",
    instruction=TRAVEL_AGENT_INSTRUCTION,
    tools=[
        research_destination,
        research_flights,
        research_hotels,
        build_travel_itinerary,
        sync_trip_to_calendar,
        save_trip_plan,
        list_trip_plans,
    ],
)
