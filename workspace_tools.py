"""Google Workspace Function Tools for Google ADK Agents (Phase 5).

Provides tools for:
- Google Calendar: list_calendar_events, create_calendar_event
- Gmail: search_email, get_email, summarize_email, send_email, create_email_draft
- Google Drive: search_drive
- Google Contacts: search_contacts
"""

import base64
import logging
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from typing import Dict, List, Optional

from pa_agent.workspace_auth import (
    get_calendar_service,
    get_contacts_service,
    get_drive_service,
    get_gmail_service,
)

logger = logging.getLogger("workspace_tools")


# ---------------------------------------------------------------------------
# 1. Google Calendar Tools
# ---------------------------------------------------------------------------

def list_calendar_events(
    time_min_iso: Optional[str] = None,
    time_max_iso: Optional[str] = None,
    max_results: int = 10,
) -> Dict:
    """Lists upcoming calendar events from the user's primary Google Calendar.

    Args:
        time_min_iso: Start of time range in ISO 8601 format (defaults to current time).
        time_max_iso: End of time range in ISO 8601 format (defaults to 7 days from now).
        max_results: Maximum number of events to return (default 10).
    """
    service = get_calendar_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Google Calendar is not authorized. Please run auth.py first.",
            "events": [],
        }

    now = datetime.now(timezone.utc)
    t_min = time_min_iso or now.isoformat()
    t_max = time_max_iso or (now + timedelta(days=7)).isoformat()

    try:
        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=t_min,
                timeMax=t_max,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        items = events_result.get("items", [])
        formatted_events = []
        for event in items:
            start = event.get("start", {}).get("dateTime", event.get("start", {}).get("date"))
            end = event.get("end", {}).get("dateTime", event.get("end", {}).get("date"))
            formatted_events.append({
                "id": event.get("id"),
                "summary": event.get("summary", "Untitled Event"),
                "description": event.get("description", ""),
                "start": start,
                "end": end,
                "html_link": event.get("htmlLink"),
                "attendees": [a.get("email") for a in event.get("attendees", []) if "email" in a],
            })

        logger.info(f"[CALENDAR] Retrieved {len(formatted_events)} events.")
        return {
            "status": "success",
            "count": len(formatted_events),
            "events": formatted_events,
        }
    except Exception as e:
        logger.error(f"[CALENDAR LIST ERROR]: {e}")
        return {"status": "error", "message": str(e), "events": []}


def create_calendar_event(
    summary: str,
    start_time_iso: str,
    end_time_iso: str,
    description: Optional[str] = None,
    location: Optional[str] = None,
    attendees: Optional[List[str]] = None,
) -> Dict:
    """Creates a new event on the user's primary Google Calendar.

    Args:
        summary: Title of the event.
        start_time_iso: Event start datetime in ISO 8601 format (e.g. '2026-08-31T10:00:00Z').
        end_time_iso: Event end datetime in ISO 8601 format (e.g. '2026-08-31T11:00:00Z').
        description: Optional event description or notes.
        location: Optional event location.
        attendees: Optional list of attendee email addresses.
    """
    service = get_calendar_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Google Calendar is not authorized. Please run auth.py first.",
        }

    event_body = {
        "summary": summary,
        "description": description or "",
        "location": location or "",
        "start": {"dateTime": start_time_iso},
        "end": {"dateTime": end_time_iso},
    }
    if attendees:
        event_body["attendees"] = [{"email": email} for email in attendees]

    try:
        created_event = service.events().insert(calendarId="primary", body=event_body).execute()
        logger.info(f"[CALENDAR CREATED]: id={created_event.get('id')} summary='{summary}'")
        return {
            "status": "success",
            "event": {
                "id": created_event.get("id"),
                "summary": created_event.get("summary"),
                "start": created_event.get("start", {}).get("dateTime"),
                "end": created_event.get("end", {}).get("dateTime"),
                "html_link": created_event.get("htmlLink"),
            },
        }
    except Exception as e:
        logger.error(f"[CALENDAR CREATE ERROR]: {e}")
        return {"status": "error", "message": str(e)}


# ---------------------------------------------------------------------------
# 2. Gmail Tools
# ---------------------------------------------------------------------------

def search_email(query: str = "is:unread", max_results: int = 5) -> Dict:
    """Searches Gmail for messages matching a search query.

    Args:
        query: Gmail search query syntax (e.g. 'is:unread', 'from:boss', 'subject:invoice').
        max_results: Maximum messages to list (default 5).
    """
    service = get_gmail_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Gmail is not authorized. Please run auth.py first.",
            "messages": [],
        }

    try:
        results = service.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
        messages_meta = results.get("messages", [])
        detailed_messages = []

        for m in messages_meta:
            msg_data = service.users().messages().get(userId="me", id=m["id"], format="metadata").execute()
            headers = {h["name"].lower(): h["value"] for h in msg_data.get("payload", {}).get("headers", [])}
            detailed_messages.append({
                "id": m["id"],
                "thread_id": m.get("threadId"),
                "subject": headers.get("subject", "No Subject"),
                "from": headers.get("from", "Unknown"),
                "date": headers.get("date", ""),
                "snippet": msg_data.get("snippet", ""),
            })

        logger.info(f"[GMAIL SEARCH] Query '{query}' found {len(detailed_messages)} emails.")
        return {
            "status": "success",
            "query": query,
            "count": len(detailed_messages),
            "messages": detailed_messages,
        }
    except Exception as e:
        logger.error(f"[GMAIL SEARCH ERROR]: {e}")
        return {"status": "error", "message": str(e), "messages": []}


def get_email(message_id: str) -> Dict:
    """Retrieves full details and body content of a specific Gmail message by ID.

    Args:
        message_id: The unique Gmail message ID.
    """
    service = get_gmail_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Gmail is not authorized. Please run auth.py first.",
        }

    try:
        msg = service.users().messages().get(userId="me", id=message_id, format="full").execute()
        payload = msg.get("payload", {})
        headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}

        # Extract message body text
        body_text = ""
        if "parts" in payload:
            for part in payload["parts"]:
                if part.get("mimeType") == "text/plain":
                    data = part.get("body", {}).get("data", "")
                    if data:
                        body_text = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
                        break
        elif "body" in payload:
            data = payload.get("body", {}).get("data", "")
            if data:
                body_text = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")

        return {
            "status": "success",
            "id": message_id,
            "thread_id": msg.get("threadId"),
            "subject": headers.get("subject", "No Subject"),
            "from": headers.get("from", "Unknown"),
            "to": headers.get("to", ""),
            "date": headers.get("date", ""),
            "snippet": msg.get("snippet", ""),
            "body": body_text or msg.get("snippet", ""),
        }
    except Exception as e:
        logger.error(f"[GMAIL GET ERROR]: {e}")
        return {"status": "error", "message": str(e)}


def summarize_email(message_id: str) -> Dict:
    """Fetches an email and extracts key topics and summary information.

    Args:
        message_id: The unique Gmail message ID.
    """
    email_data = get_email(message_id)
    if email_data.get("status") != "success":
        return email_data

    body = email_data.get("body", "")
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    content_preview = " ".join(lines[:6]) if lines else email_data.get("snippet", "")

    summary_text = (
        f"📧 Email: {email_data.get('subject')}\n"
        f"From: {email_data.get('from')}\n"
        f"Date: {email_data.get('date')}\n\n"
        f"Preview:\n{content_preview}"
    )

    return {
        "status": "success",
        "message_id": message_id,
        "subject": email_data.get("subject"),
        "from": email_data.get("from"),
        "summary": summary_text,
    }


def send_email(to: str, subject: str, body: str) -> Dict:
    """Sends an email directly from the user's Gmail account.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Main text body of the email.
    """
    service = get_gmail_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Gmail is not authorized. Please run auth.py first.",
        }

    try:
        message = MIMEText(body)
        message["to"] = to
        message["subject"] = subject
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        sent = service.users().messages().send(userId="me", body={"raw": raw_message}).execute()
        return {"status": "success", "message_id": sent.get("id"), "to": to, "subject": subject}
    except Exception as e:
        logger.error(f"[GMAIL SEND ERROR]: {e}")
        return {"status": "error", "message": str(e)}


def create_email_draft(to: str, subject: str, body: str) -> Dict:
    """Creates a draft email in the user's Gmail account.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Main text body of the email.
    """
    service = get_gmail_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Gmail is not authorized. Please run auth.py first.",
        }

    try:
        message = MIMEText(body)
        message["to"] = to
        message["subject"] = subject
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        draft = service.users().drafts().create(userId="me", body={"message": {"raw": raw_message}}).execute()
        return {"status": "success", "draft_id": draft.get("id"), "to": to, "subject": subject}
    except Exception as e:
        logger.error(f"[GMAIL DRAFT ERROR]: {e}")
        return {"status": "error", "message": str(e)}


# ---------------------------------------------------------------------------
# 3. Google Drive Tools
# ---------------------------------------------------------------------------

def search_drive(query: str = "", max_results: int = 10) -> Dict:
    """Searches Google Drive for files and documents matching a keyword or query.

    Args:
        query: Filename or content search term (e.g. 'report', 'finances', 'PRD').
        max_results: Maximum files to return (default 10).
    """
    service = get_drive_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Google Drive is not authorized. Please run auth.py first.",
            "files": [],
        }

    try:
        drive_query = f"name contains '{query}' and trashed = false" if query and not ("contains" in query or "=" in query) else query
        if not drive_query:
            drive_query = "trashed = false"

        results = (
            service.files()
            .list(
                q=drive_query,
                pageSize=max_results,
                fields="files(id, name, mimeType, webViewLink, modifiedTime, size)",
            )
            .execute()
        )
        files = results.get("files", [])
        logger.info(f"[DRIVE SEARCH] Query '{query}' found {len(files)} files.")
        return {
            "status": "success",
            "query": query,
            "count": len(files),
            "files": [
                {
                    "id": f.get("id"),
                    "name": f.get("name"),
                    "mime_type": f.get("mimeType"),
                    "link": f.get("webViewLink"),
                    "modified_time": f.get("modifiedTime"),
                }
                for f in files
            ],
        }
    except Exception as e:
        logger.error(f"[DRIVE SEARCH ERROR]: {e}")
        return {"status": "error", "message": str(e), "files": []}


# ---------------------------------------------------------------------------
# 4. Google Contacts / People Tools
# ---------------------------------------------------------------------------

def search_contacts(query: str) -> Dict:
    """Searches Google Contacts for names, email addresses, or phone numbers.

    Args:
        query: Name or email search string.
    """
    service = get_contacts_service()
    if not service:
        return {
            "status": "unauthorized",
            "message": "Google Contacts is not authorized. Please run auth.py first.",
            "contacts": [],
        }

    try:
        res = service.people().searchContacts(query=query, readMask="names,emailAddresses,phoneNumbers").execute()
        results = res.get("results", [])
        contacts = []
        for r in results:
            person = r.get("person", {})
            names = [n.get("displayName") for n in person.get("names", []) if n.get("displayName")]
            emails = [e.get("value") for e in person.get("emailAddresses", []) if e.get("value")]
            phones = [p.get("value") for p in person.get("phoneNumbers", []) if p.get("value")]
            contacts.append({
                "names": names,
                "emails": emails,
                "phones": phones,
            })
        return {"status": "success", "count": len(contacts), "contacts": contacts}
    except Exception as e:
        logger.error(f"[CONTACTS SEARCH ERROR]: {e}")
        return {"status": "error", "message": str(e), "contacts": []}
