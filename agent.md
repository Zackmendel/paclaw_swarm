# Personal Assistant Agent Build Instructions (`agent.md`)

This file guides the autonomous implementation of the **Personal AI OS** using Google ADK (Agent Development Kit). Follow all instructions below strictly.

---

## 🚀 Key Directives & Architectural Principles

1. **Build Location & Local Execution**:
   - Work within the `pa_agent` directory as the workspace for all codebase files.
   - Use the virtual environment located in `/home/zackmendel/projects/google_adk/002_adk_hackathon/.venv` (or `personal_assistant` virtual environment).
   - Store all test files inside a dedicated `tests/` directory within `pa_agent` (`pa_agent/tests/`) to prevent clutter.
   - Maintain compatibility so that running `adk web` from within the `pa_agent` folder loads and executes the agent correctly.

2. **Google ADK MCP as Guide**:
   - Consult Google ADK documentation and patterns via the ADK MCP server / documentation sources when building ADK components, tools, and agent workflows.

3. **Phase-by-Phase Execution & Human Verification**:
   - Implement Phase 0 through Phase 15 strictly sequentially.
   - Uncheck Phase boxes in [`Personal_AI_OS_PRD_and_Build_Plan.md`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/Personal_AI_OS_PRD_and_Build_Plan.md) prior to starting.
   - **STRICT Mandatory Human Verification Gate**: Stop after completing each phase, update the phase status in the PRD, run tests/verifications, present evidence, and **WAIT for explicit human approval before checking phase boxes or proceeding to the next phase**. Never auto-advance or mark a phase as complete without the user's explicit confirmation.

4. **Environment & Configuration**:
   - Use the pre-configured `.env` file present in the `pa_agent/` folder. Never commit credentials or secrets.

---

## 📋 Execution Roadmap (Phases 0 - 15)

### Phase 0: Project Bootstrap
- **Goal**: Set up local ADK + Vertex AI environment, dependencies (`uv`), `.env`, and base test structure (`tests/`).
- **Verification Gate**: `adk web` starts locally, agent responds using Vertex AI Gemini. Stop for human sign-off.

### Phase 1: Orchestrator Skeleton
- **Goal**: Root orchestrator agent, system instructions, basic intent classification, structured delegation, and specialist agent placeholders (`todo_agent`, `research_agent`, `finance_agent`).
- **Verification Gate**: Task routing logs visible during delegation. Stop for human sign-off.

### Phase 2: Persistent Task System
- **Goal**: Supabase/PostgreSQL schema (`tasks`, `projects`), CRUD tools (`create_task`, `list_tasks`, etc.), task agent implementation.
- **Verification Gate**: Run task tools, verify state persistence surviving app restart. Stop for human sign-off.

### Phase 3: Scheduler + Notifications
- **Goal**: Scheduler for polling/reminders, notification abstraction, Telegram bot trigger setup, morning briefing job foundation.
- **Verification Gate**: Scheduled reminder notification triggers cleanly. Stop for human sign-off.

### Phase 4: Telegram Interface
- **Goal**: Telegram bot polling/webhook adapter, mapping Telegram users to internal sessions, interactive responses, and file uploads.
- **Verification Gate**: E2E command test via Telegram UI. Stop for human sign-off.

### Phase 5: Google Workspace Integration
- **Goal**: Gmail, Google Calendar, Google Drive OAuth integration and tools (`list_calendar_events`, `search_email`, `search_drive`).
- **Verification Gate**: Live query returning real Google Workspace data. Stop for human sign-off.

### Phase 6: Autonomous Morning Briefing
- **Goal**: Workflow assembling calendar, priority/overdue tasks, unread emails, and delivering a consolidated Telegram briefing.
- **Verification Gate**: Manual trigger and automated daily schedule test. Stop for human sign-off.

### Phase 7: Personal Finance Agent
- **Goal**: Financial transaction schema, expense/income tools, categorization, multi-currency reporting.
- **Verification Gate**: Persisted transaction logging and monthly report reconciliation. Stop for human sign-off.

### Phase 8: Research + News Agent
- **Goal**: Web search tools, source tracking, research report schema, news monitoring, topic preferences.
- **Verification Gate**: Structured research report output with preserved sources. Stop for human sign-off.

### Phase 9: Stock & Market Intelligence
- **Goal**: Market data tools using `yfinance`, historical analysis, asset comparison, crypto support, watchlist monitoring.
- **Verification Gate**: Data-driven financial analysis without model hallucination. Stop for human sign-off.

### Phase 10: Content Creation Pipeline
- **Goal**: Content agent delegating to research, fact checker, social media writers (LinkedIn, X, Medium), editor, approval workflow.
- **Verification Gate**: Multi-stage content draft generation pending approval. Stop for human sign-off.

### Phase 11: Business & Data Analysis Agent
- **Goal**: Database analytical queries, CSV upload handler, safe execution sandbox, automated business reporting.
- **Verification Gate**: Verification of agent analytical outputs against manual SQL/data checks. Stop for human sign-off.

### Phase 12: Travel Planning Agent
- **Goal**: Destination research, flight/hotel lookup, itinerary generation, budget calculation, calendar export.
- **Verification Gate**: End-to-end trip itinerary generation with approval prompt. Stop for human sign-off.

### Phase 13: Autonomous Event System
- **Goal**: Event triggers (emails, overdue tasks, market alerts, calendar events) initiating background agent routines.
- **Verification Gate**: Background agent execution triggered without direct user input. Stop for human sign-off.

### Phase 14: Operations Activity Dashboard
- **Goal**: Web UI (FastAPI backend + frontend) visualizing agent runs, execution trees, tasks, approvals, and system state.
- **Verification Gate**: Complete dashboard observability of agent runs without inspecting CLI logs. Stop for human sign-off.

### Phase 15: Evaluation & Reliability Suite
- **Goal**: Automated evaluation tests covering intent routing, tool accuracy, state consistency, approval safety, error recovery, and idempotency in `tests/`.
- **Verification Gate**: Full test suite pass across all evaluation cases. Stop for human sign-off.

---

## 📌 Definition of Done per Phase

Every phase must meet the following criteria before requesting human sign-off:
1. Code implementation complete.
2. Unit and integration tests written in `tests/` and passing.
3. Verification steps from `Personal_AI_OS_PRD_and_Build_Plan.md` performed.
4. Update phase checkbox in `Personal_AI_OS_PRD_and_Build_Plan.md`.
5. Present verification evidence to the user and request approval to move to the next phase.
