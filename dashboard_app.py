"""FastAPI Backend Application for Personal AI OS Activity Dashboard (Phase 14).

Provides REST APIs for:
- /api/overview
- /api/agent-runs
- /api/run-detail/{run_id}
- /api/tasks
- /api/tasks/{task_id}/complete
- /api/approvals
- /api/approvals/{approval_id}/decide
- /api/preferences
- / (Serves Web Operations Dashboard HTML)
"""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from pa_agent.db import (
    AgentRunRecord,
    Approval,
    BriefingLog,
    SessionLocal,
    Task,
    TaskPriority,
    TaskStatus,
    TopicPreference,
    UserMapping,
    WatchlistItem,
)
from pa_agent.workspace_tools import list_calendar_events

logger = logging.getLogger("dashboard_api")

app = FastAPI(
    title="Personal AI OS Web Operations Center",
    description="Live operations center and dashboard for Personal AI OS agent runs, tasks, and approvals.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

SUB_AGENTS_ROSTER = [
    {"name": "todo_agent", "role": "Tasks & Projects", "status": "active"},
    {"name": "travel_agent", "role": "Travel & Itineraries", "status": "active"},
    {"name": "analytics_agent", "role": "Business & CSV Analysis", "status": "active"},
    {"name": "content_agent", "role": "Multi-Platform Content", "status": "active"},
    {"name": "research_agent", "role": "Deep Web Investigation", "status": "active"},
    {"name": "news_agent", "role": "Daily News Digests", "status": "active"},
    {"name": "finance_agent", "role": "Expense & Income Tracking", "status": "active"},
    {"name": "market_agent", "role": "Stock & Crypto Intelligence", "status": "active"},
    {"name": "scheduler_agent", "role": "Reminders & Proactive Loops", "status": "active"},
    {"name": "workspace_agent", "role": "Google Calendar / Gmail / Drive", "status": "active"},
]


class DecisionRequest(BaseModel):
    decision: str  # approved | rejected


class LogRunRequest(BaseModel):
    agent_name: str
    query: str
    status: str = "completed"
    duration_ms: int = 0
    tools_used: Optional[List[str]] = None
    execution_steps: Optional[List[Dict[str, Any]]] = None
    result_summary: Optional[str] = None
    user_id: str = "default"


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    """Serves the Web Operations Dashboard index.html."""
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return HTMLResponse("<h1>Personal AI OS Web Operations Center</h1><p>Dashboard UI loading...</p>")


@app.get("/api/overview")
def get_overview(user_id: str = "default"):
    """Returns aggregated high-level statistics, active agents, tasks, and today's schedule."""
    session = SessionLocal()
    try:
        pending_count = session.query(Task).filter(Task.status == TaskStatus.PENDING).count()
        completed_count = session.query(Task).filter(Task.status == TaskStatus.COMPLETED).count()
        urgent_count = (
            session.query(Task)
            .filter(Task.status == TaskStatus.PENDING, Task.priority == TaskPriority.URGENT)
            .count()
        )
        approvals_count = session.query(Approval).filter(Approval.status == "pending").count()

        # Recent briefing
        recent_briefing = (
            session.query(BriefingLog)
            .filter(BriefingLog.user_id == user_id)
            .order_by(BriefingLog.delivered_at.desc())
            .first()
        )

        # Calendar events preview
        cal_res = list_calendar_events(max_results=3)
        calendar_events = cal_res.get("events", []) if cal_res.get("status") == "success" else []

        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stats": {
                "pending_tasks": pending_count,
                "completed_tasks": completed_count,
                "urgent_tasks": urgent_count,
                "pending_approvals": approvals_count,
            },
            "sub_agents_roster": SUB_AGENTS_ROSTER,
            "today_schedule": calendar_events,
            "latest_briefing_preview": (
                recent_briefing.briefing_content[:250] + "..." if recent_briefing else "No briefing logged today."
            ),
        }
    finally:
        session.close()


@app.get("/api/agent-runs")
def list_agent_runs(user_id: str = "default"):
    """Returns agent execution history with status badges and durations."""
    session = SessionLocal()
    try:
        runs = (
            session.query(AgentRunRecord)
            .filter(AgentRunRecord.user_id == user_id)
            .order_by(AgentRunRecord.created_at.desc())
            .limit(50)
            .all()
        )
        return {
            "status": "success",
            "count": len(runs),
            "runs": [
                {
                    "id": r.id,
                    "agent_name": r.agent_name,
                    "query": r.query,
                    "status": r.status,
                    "duration_ms": r.duration_ms,
                    "tools_used": r.tools_used or [],
                    "result_summary": r.result_summary,
                    "created_at": r.created_at.isoformat() if r.created_at else "",
                }
                for r in runs
            ],
        }
    finally:
        session.close()


@app.get("/api/run-detail/{run_id}")
def get_run_detail(run_id: str):
    """Returns the visual execution tree and complete details for an agent run."""
    session = SessionLocal()
    try:
        run = session.query(AgentRunRecord).filter(AgentRunRecord.id == run_id).first()
        if not run:
            raise HTTPException(status_code=404, detail=f"Agent run '{run_id}' not found.")

        # Default execution tree fallback if steps were empty
        steps = run.execution_steps or [
            {"step": 1, "actor": "Root Orchestrator", "action": f"Classified intent -> {run.agent_name}"},
            {"step": 2, "actor": run.agent_name, "action": f"Invoked tools: {', '.join(run.tools_used or ['None'])}"},
            {"step": 3, "actor": run.agent_name, "action": "Formatted response & completed execution"},
        ]

        return {
            "status": "success",
            "run": {
                "id": run.id,
                "agent_name": run.agent_name,
                "query": run.query,
                "status": run.status,
                "duration_ms": run.duration_ms,
                "tools_used": run.tools_used or [],
                "execution_tree": steps,
                "result_summary": run.result_summary,
                "created_at": run.created_at.isoformat() if run.created_at else "",
            },
        }
    finally:
        session.close()


@app.post("/api/agent-runs/log")
def log_agent_run(req: LogRunRequest):
    """Logs a new agent execution trace into the database."""
    session = SessionLocal()
    try:
        record = AgentRunRecord(
            id=str(uuid.uuid4()),
            user_id=req.user_id,
            agent_name=req.agent_name,
            query=req.query,
            status=req.status,
            duration_ms=req.duration_ms,
            tools_used=req.tools_used or [],
            execution_steps=req.execution_steps or [],
            result_summary=req.result_summary,
            created_at=datetime.now(timezone.utc),
        )
        session.add(record)
        session.commit()
        return {"status": "success", "run_id": record.id}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/tasks")
def list_tasks(status: Optional[str] = None):
    """Returns tasks list with optional status filter."""
    session = SessionLocal()
    try:
        query = session.query(Task)
        if status:
            query = query.filter(Task.status == status)
        tasks = query.order_by(Task.created_at.desc()).all()
        return {
            "status": "success",
            "count": len(tasks),
            "tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "description": t.description,
                    "status": t.status.value if hasattr(t.status, "value") else str(t.status),
                    "priority": t.priority.value if hasattr(t.priority, "value") else str(t.priority),
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                    "created_at": t.created_at.isoformat() if t.created_at else "",
                }
                for t in tasks
            ],
        }
    finally:
        session.close()


@app.post("/api/tasks/{task_id}/complete")
def complete_task(task_id: str):
    """Marks a task as completed."""
    session = SessionLocal()
    try:
        t = session.query(Task).filter(Task.id == task_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Task not found")
        t.status = TaskStatus.COMPLETED
        t.completed_at = datetime.now(timezone.utc)
        session.commit()
        return {"status": "success", "message": f"Task '{t.title}' marked completed."}
    finally:
        session.close()


@app.get("/api/approvals")
def list_approvals():
    """Lists pending human approval requests."""
    session = SessionLocal()
    try:
        approvals = (
            session.query(Approval)
            .filter(Approval.status == "pending")
            .order_by(Approval.created_at.desc())
            .all()
        )
        return {
            "status": "success",
            "count": len(approvals),
            "approvals": [
                {
                    "id": a.id,
                    "action_type": a.action_type,
                    "payload": a.payload,
                    "status": a.status,
                    "created_at": a.created_at.isoformat() if a.created_at else "",
                }
                for a in approvals
            ],
        }
    finally:
        session.close()


@app.post("/api/approvals/{approval_id}/decide")
def decide_approval(approval_id: str, req: DecisionRequest):
    """Records human approval decision (approved or rejected)."""
    dec = req.decision.strip().lower()
    if dec not in ["approved", "rejected"]:
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")

    session = SessionLocal()
    try:
        approval = session.query(Approval).filter(Approval.id == approval_id).first()
        if not approval:
            raise HTTPException(status_code=404, detail="Approval request not found.")
        approval.status = dec
        session.commit()
        return {"status": "success", "approval_id": approval.id, "decision": dec}
    finally:
        session.close()


@app.get("/api/preferences")
def get_preferences(user_id: str = "default"):
    """Returns monitored news topic preferences, stock/crypto watchlists, and user mappings."""
    session = SessionLocal()
    try:
        topics = session.query(TopicPreference).filter(TopicPreference.user_id == user_id).all()
        watchlists = session.query(WatchlistItem).filter(WatchlistItem.user_id == user_id).all()
        mappings = session.query(UserMapping).all()

        return {
            "status": "success",
            "monitored_topics": [t.topic for t in topics],
            "watchlists": [w.symbol for w in watchlists],
            "user_mappings_count": len(mappings),
        }
    finally:
        session.close()


@app.post("/api/telegram-webhook")
async def telegram_webhook(update: Dict[str, Any]):
    """Receives webhook updates directly from Telegram and replies back to the user."""
    import httpx
    from pa_agent.notifications import TELEGRAM_BOT_TOKEN
    from pa_agent.telegram_bot import process_telegram_message_async

    if not TELEGRAM_BOT_TOKEN:
        return {"status": "ignored", "reason": "No bot token configured"}

    try:
        # 1. Check for standard text message
        if "message" in update and "text" in update["message"]:
            msg = update["message"]
            chat_id = msg["chat"]["id"]
            user_id = msg["from"]["id"]
            username = msg["from"].get("username", msg["from"].get("first_name", "User"))
            text = msg["text"].strip()

            # Process with orchestrator
            reply_text = await process_telegram_message_async(user_id, text, username)

            # Send reply directly to Telegram API from Cloud Run
            async with httpx.AsyncClient(timeout=15.0) as client:
                await client.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={"chat_id": chat_id, "text": reply_text, "parse_mode": "HTML"},
                )
            return {"status": "ok"}

        # 2. Check for callback query (inline buttons like approvals)
        elif "callback_query" in update:
            cb = update["callback_query"]
            chat_id = cb["message"]["chat"]["id"]
            data = cb.get("data", "")
            cb_id = cb["id"]

            if data.startswith("approve_") or data.startswith("reject_"):
                parts = data.split("_", 1)
                decision = "approved" if parts[0] == "approve" else "rejected"
                app_id = parts[1]
                dec_res = decide_approval(app_id, DecisionRequest(decision=decision))
                resp_text = f"✅ Action <b>{decision.upper()}</b>."

                async with httpx.AsyncClient(timeout=15.0) as client:
                    await client.post(
                        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/answerCallbackQuery",
                        json={"callback_query_id": cb_id, "text": f"Marked as {decision}"},
                    )
                    await client.post(
                        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                        json={"chat_id": chat_id, "text": resp_text, "parse_mode": "HTML"},
                    )
            return {"status": "ok"}

        return {"status": "ignored"}
    except Exception as e:
        logger.error(f"[TELEGRAM WEBHOOK ERROR]: {e}")
        return {"status": "error", "message": str(e)}


@app.post("/api/telegram-webhook/setup")
async def setup_telegram_webhook():
    """Configures Telegram servers to send updates to this Cloud Run instance."""
    import httpx
    from pa_agent.notifications import TELEGRAM_BOT_TOKEN

    if not TELEGRAM_BOT_TOKEN:
        raise HTTPException(status_code=400, detail="TELEGRAM_BOT_TOKEN is not configured.")

    cloud_run_url = os.getenv("CLOUD_RUN_URL", "https://pa-agent-135768620713.us-central1.run.app")
    webhook_url = f"{cloud_run_url.rstrip('/')}/api/telegram-webhook"

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/setWebhook",
            params={"url": webhook_url},
        )
        data = resp.json()
        return {
            "status": "success" if data.get("ok") else "failed",
            "webhook_url": webhook_url,
            "telegram_response": data,
        }
