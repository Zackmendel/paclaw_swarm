"""Unit and Integration tests for Phase 5 Google Workspace Integration."""

import base64
import unittest
from unittest.mock import MagicMock, patch

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.workspace_agent import workspace_agent
from pa_agent.workspace_auth import find_client_secret_path, get_token_storage_path
from pa_agent.workspace_tools import (
    create_calendar_event,
    get_email,
    list_calendar_events,
    search_drive,
    search_email,
    summarize_email,
)


class TestPhase5WorkspaceIntegration(unittest.TestCase):

    def test_workspace_agent_initialization(self):
        self.assertEqual(workspace_agent.name, "workspace_agent")
        self.assertGreaterEqual(len(workspace_agent.tools), 6)
        tool_names = [t.__name__ for t in workspace_agent.tools]
        self.assertIn("list_calendar_events", tool_names)
        self.assertIn("create_calendar_event", tool_names)
        self.assertIn("search_email", tool_names)
        self.assertIn("get_email", tool_names)
        self.assertIn("summarize_email", tool_names)
        self.assertIn("search_drive", tool_names)

    def test_orchestrator_sub_agent_registration(self):
        sub_agent_names = [sa.name for sa in orchestrator_agent.sub_agents]
        self.assertIn("workspace_agent", sub_agent_names)

    def test_unauthorized_graceful_handling(self):
        with patch("pa_agent.workspace_tools.get_calendar_service", return_value=None), \
             patch("pa_agent.workspace_tools.get_gmail_service", return_value=None), \
             patch("pa_agent.workspace_tools.get_drive_service", return_value=None):
            
            cal_res = list_calendar_events()
            self.assertEqual(cal_res["status"], "unauthorized")

            create_cal_res = create_calendar_event("Meeting", "2026-09-01T10:00:00Z", "2026-09-01T11:00:00Z")
            self.assertEqual(create_cal_res["status"], "unauthorized")

            mail_res = search_email("is:unread")
            self.assertEqual(mail_res["status"], "unauthorized")

            drive_res = search_drive("Finances")
            self.assertEqual(drive_res["status"], "unauthorized")

    @patch("pa_agent.workspace_tools.get_calendar_service")
    def test_list_calendar_events_mocked(self, mock_get_service):
        mock_service = MagicMock()
        mock_get_service.return_value = mock_service

        mock_events_list = {
            "items": [
                {
                    "id": "evt_101",
                    "summary": "Team Weekly Sync",
                    "start": {"dateTime": "2026-09-01T10:00:00Z"},
                    "end": {"dateTime": "2026-09-01T11:00:00Z"},
                    "htmlLink": "https://calendar.google.com/event?eid=101",
                    "attendees": [{"email": "zack@example.com"}],
                }
            ]
        }
        mock_service.events().list().execute.return_value = mock_events_list

        res = list_calendar_events(time_min_iso="2026-09-01T00:00:00Z")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["events"][0]["summary"], "Team Weekly Sync")
        self.assertEqual(res["events"][0]["id"], "evt_101")

    @patch("pa_agent.workspace_tools.get_calendar_service")
    def test_create_calendar_event_mocked(self, mock_get_service):
        mock_service = MagicMock()
        mock_get_service.return_value = mock_service

        mock_service.events().insert().execute.return_value = {
            "id": "evt_202",
            "summary": "Project Review with Stakeholders",
            "start": {"dateTime": "2026-09-02T14:00:00Z"},
            "end": {"dateTime": "2026-09-02T15:00:00Z"},
            "htmlLink": "https://calendar.google.com/event?eid=202",
        }

        res = create_calendar_event(
            summary="Project Review with Stakeholders",
            start_time_iso="2026-09-02T14:00:00Z",
            end_time_iso="2026-09-02T15:00:00Z",
            description="Discussing Q3 roadmaps",
            attendees=["stakeholder@example.com"],
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["event"]["id"], "evt_202")
        self.assertEqual(res["event"]["summary"], "Project Review with Stakeholders")

    @patch("pa_agent.workspace_tools.get_gmail_service")
    def test_search_and_get_email_mocked(self, mock_get_service):
        mock_service = MagicMock()
        mock_get_service.return_value = mock_service

        mock_service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_001", "threadId": "thr_001"}]
        }
        
        encoded_body = base64.urlsafe_b64encode(b"Hi Zack,\nPlease review the SME Biz proposal attached.\nBest regards").decode("utf-8")
        
        mock_service.users().messages().get().execute.return_value = {
            "id": "msg_001",
            "threadId": "thr_001",
            "snippet": "Please review the SME Biz proposal",
            "payload": {
                "headers": [
                    {"name": "Subject", "value": "SME Biz Partnership Proposal"},
                    {"name": "From", "value": "partner@smebiz.com"},
                    {"name": "Date", "value": "Mon, 31 Aug 2026 12:00:00 +0000"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {"data": encoded_body},
                    }
                ],
            },
        }

        # Test search
        search_res = search_email("SME Biz")
        self.assertEqual(search_res["status"], "success")
        self.assertEqual(search_res["count"], 1)

        # Test get_email
        get_res = get_email("msg_001")
        self.assertEqual(get_res["status"], "success")
        self.assertEqual(get_res["subject"], "SME Biz Partnership Proposal")
        self.assertIn("SME Biz proposal", get_res["body"])

        # Test summarize_email
        summary_res = summarize_email("msg_001")
        self.assertEqual(summary_res["status"], "success")
        self.assertIn("SME Biz Partnership Proposal", summary_res["summary"])

    @patch("pa_agent.workspace_tools.get_drive_service")
    def test_search_drive_mocked(self, mock_get_service):
        mock_service = MagicMock()
        mock_get_service.return_value = mock_service

        mock_service.files().list().execute.return_value = {
            "files": [
                {
                    "id": "file_888",
                    "name": "Q3_Financial_Analysis.pdf",
                    "mimeType": "application/pdf",
                    "webViewLink": "https://drive.google.com/file/d/888/view",
                    "modifiedTime": "2026-08-30T10:00:00Z",
                }
            ]
        }

        res = search_drive("Financial")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["files"][0]["name"], "Q3_Financial_Analysis.pdf")
        self.assertEqual(res["files"][0]["id"], "file_888")

    def test_auth_client_secret_detection(self):
        path = find_client_secret_path()
        self.assertIsNotNone(path)
        self.assertTrue(path.endswith("client_secret.json"))


if __name__ == "__main__":
    unittest.main()
