"""Unit and Integration tests for Phase 12 Travel Agent & Tools."""

import os
import unittest
from unittest.mock import MagicMock, patch

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.db import Approval, Base, SessionLocal, TripItinerary, engine
from pa_agent.travel_agent import travel_agent
from pa_agent.travel_tools import (
    build_travel_itinerary,
    list_trip_plans,
    research_destination,
    research_flights,
    research_hotels,
    save_trip_plan,
    sync_trip_to_calendar,
)


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase12TravelPlanning(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_agent_initialization_and_registration(self):
        self.assertEqual(travel_agent.name, "travel_agent")
        self.assertEqual(len(travel_agent.tools), 7)

        sub_agent_names = [sa.name for sa in orchestrator_agent.sub_agents]
        self.assertIn("travel_agent", sub_agent_names)

    def test_research_destination_and_services(self):
        # 1. Destination
        dest = research_destination("London")
        self.assertEqual(dest["status"], "success")
        self.assertEqual(dest["destination"], "London")
        self.assertEqual(dest["country"], "United Kingdom")
        self.assertIn("British Museum", dest["top_attractions"])

        # 2. Flights
        flights = research_flights("JFK", "LHR", depart_date="2026-09-15")
        self.assertEqual(flights["status"], "success")
        self.assertEqual(len(flights["all_options"]), 3)
        self.assertGreater(flights["recommended_flight"]["estimated_price_usd"], 0)

        # 3. Hotels
        hotels = research_hotels("London", budget_tier="moderate", nights=4)
        self.assertEqual(hotels["status"], "success")
        self.assertEqual(hotels["rate_per_night_usd"], 180.0)
        self.assertEqual(hotels["estimated_total_usd"], 720.0)

    def test_build_travel_itinerary_5_day_london(self):
        itinerary = build_travel_itinerary(
            destination="London",
            days=5,
            budget=2500.0,
            start_date="2026-09-15",
        )
        self.assertEqual(itinerary["status"], "success")
        self.assertEqual(itinerary["destination"], "London")
        self.assertEqual(itinerary["duration_days"], 5)
        self.assertEqual(len(itinerary["schedule"]), 5)

        # Check Day 1 and Day 5
        self.assertEqual(itinerary["schedule"][0]["day"], 1)
        self.assertEqual(itinerary["schedule"][4]["day"], 5)

        # Check budget breakdown math
        b = itinerary["budget"]
        self.assertGreater(b["flights_usd"], 0)
        self.assertGreater(b["hotel_usd"], 0)
        expected_total = (
            b["flights_usd"]
            + b["hotel_usd"]
            + b["food_and_dining_usd"]
            + b["activities_and_tours_usd"]
            + b["local_transport_usd"]
        )
        self.assertEqual(b["total_estimated_usd"], expected_total)
        self.assertIn("Daily Highlights", itinerary["summary"])

    def test_save_trip_plan_and_approval_workflow(self):
        itinerary = build_travel_itinerary(
            destination="London",
            days=5,
            budget=2500.0,
            start_date="2026-09-15",
        )

        res_save = save_trip_plan(
            destination="London",
            duration_days=5,
            itinerary_data=itinerary,
            request_approval=True,
            user_id="traveler_1",
        )
        self.assertEqual(res_save["status"], "success")
        trip_id = res_save["trip"]["id"]
        approval_id = res_save["trip"]["approval_id"]
        self.assertIsNotNone(approval_id)

        # Verify in DB
        session = SessionLocal()
        trip = session.query(TripItinerary).filter(TripItinerary.id == trip_id).first()
        self.assertIsNotNone(trip)
        self.assertEqual(trip.destination, "London")
        self.assertEqual(trip.duration_days, 5)
        self.assertEqual(trip.status, "pending_approval")

        approval = session.query(Approval).filter(Approval.id == approval_id).first()
        self.assertIsNotNone(approval)
        self.assertEqual(approval.action_type, "approve_travel_plan")
        self.assertEqual(approval.payload["trip_id"], trip.id)
        session.close()

        # Query list
        res_list = list_trip_plans(user_id="traveler_1")
        self.assertEqual(res_list["status"], "success")
        self.assertEqual(res_list["count"], 1)

    @patch("pa_agent.travel_tools.create_calendar_event")
    def test_sync_trip_to_calendar(self, mock_calendar):
        mock_calendar.return_value = {"status": "success", "event_id": "evt_travel_1"}

        # Save trip first
        itinerary = build_travel_itinerary("London", days=5, budget=2500.0)
        res_save = save_trip_plan("London", 5, itinerary, request_approval=False, user_id="traveler_1")
        trip_id = res_save["trip"]["id"]

        res_sync = sync_trip_to_calendar(trip_id=trip_id, user_id="traveler_1")
        self.assertEqual(res_sync["status"], "success")
        self.assertEqual(len(res_sync["calendar_events"]), 2)


if __name__ == "__main__":
    unittest.main()
