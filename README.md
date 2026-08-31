# Personal AI Operating System (`pa_agent`)

> **Google ADK Multi-Agent Assistant Architecture**  
> An autonomous, multi-specialist AI assistant built on the Google Agent Development Kit (ADK), providing proactive scheduling, task management, business analytics, travel planning, Google Workspace integration, financial tracking, market research, content creation, and an interactive Operations Dashboard with Telegram bot connectivity.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture & Specialist Roster](#architecture--specialist-roster)
- [Environment Setup & Prerequisites](#environment-setup--prerequisites)
- [🧪 Reproducible Testing Instructions](#-reproducible-testing-instructions)
  - [Quick Start: Run All Tests](#quick-start-run-all-tests)
  - [Phase-by-Phase Test Commands](#phase-by-phase-test-commands)
  - [Test Suite Breakdown Matrix](#test-suite-breakdown-matrix)
- [Running Locally](#running-locally)
  - [1. Operations Dashboard](#1-operations-dashboard)
  - [2. ADK Web Interface](#2-adk-web-interface)
- [Google Cloud Run Deployment](#google-cloud-run-deployment)
- [Telegram Bot Integration](#telegram-bot-integration)

---

## Overview

`pa_agent` is designed as a Production Personal AI Operating System. A root Orchestrator agent delegates requests dynamically to 10 specialist sub-agents, persisting state to PostgreSQL / Supabase (with fallback to SQLite) and surfacing approval requests for high-stakes actions.

---

## Architecture & Specialist Roster

| Specialist Agent | Module | Primary Capability |
| :--- | :--- | :--- |
| **Orchestrator Agent** | [`agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/agent.py) | Root intent classification & delegation router |
| **Tasks & Projects Agent** | [`todo_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/todo_agent.py) | Task creation, status updates, project grouping |
| **Google Workspace Agent** | [`workspace_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/workspace_agent.py) | Google Calendar, Gmail search/read, Drive, Contacts |
| **Finance Agent** | [`finance_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/finance_agent.py) | Income/expense logging, balance summaries, category breakdowns |
| **Market Intelligence Agent** | [`market_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/market_agent.py) | Yahoo Finance market metrics, stock/crypto analysis, watchlists |
| **Deep Research Agent** | [`research_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/research_agent.py) | Web search, webpage content extraction, research reports |
| **News Digest Agent** | [`news_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/news_agent.py) | Topic preference tracking, automated news synthesis |
| **Content Creation Agent** | [`content_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/content_agent.py) | LinkedIn posts, X threads, Medium articles, fact-checking |
| **Business Analytics Agent** | [`analytics_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/analytics_agent.py) | CSV dataset loading, metric aggregation, business reporting |
| **Travel Planning Agent** | [`travel_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/travel_agent.py) | Multi-day itineraries, flight/hotel research, calendar sync |
| **Scheduler Agent** | [`scheduler_agent.py`](file:///home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent/scheduler_agent.py) | Background proactive loop, reminders, morning briefings |

---

## Environment Setup & Prerequisites

### Python & Virtual Environment

Ensure Python 3.11+ is installed. Activate the project virtual environment:

```bash
cd /home/zackmendel/projects/google_adk/002_adk_hackathon
source .venv/bin/activate
```

### Environment Variables (`pa_agent/.env`)

Copy or configure the following variables in `pa_agent/.env`:

```env
# Vertex AI / Gemini Configuration
GOOGLE_GENAI_USE_VERTEXAI=1
GOOGLE_CLOUD_PROJECT=adk-workspace-agent
GOOGLE_CLOUD_LOCATION=us-central1

# Database Configuration (PostgreSQL / Supabase with SQLite fallback)
DATABASE_URL=postgresql://postgres.your_user:your_password@your_host.supabase.com:5432/postgres

# Telegram Bot
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_CHAT_ID=your_telegram_chat_id_here
CLOUD_RUN_URL=https://your-cloud-run-service-url.run.app
```

---

## 🧪 Reproducible Testing Instructions

The test suite consists of **101 unit and integration tests** across **16 test modules**, designed to run reproducibly in any environment using an **isolated in-memory SQLite database (`:memory:`)**.

### Quick Start: Run All Tests

To run the entire test suite in standard verbose mode:

```bash
cd /home/zackmendel/projects/google_adk/002_adk_hackathon
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" TELEGRAM_BOT_TOKEN="" python3 -m unittest discover -s pa_agent/tests -v
```

> **Expected Result**:  
> `Ran 101 tests in ~45s`  
> `OK`

---

### Phase-by-Phase Test Commands

You can run test modules individually by phase target:

```bash
cd /home/zackmendel/projects/google_adk/002_adk_hackathon
ENV_FLAGS='PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" TELEGRAM_BOT_TOKEN=""'

# Phase 0: Bootstrap & Core Imports
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase0_bootstrap.py -v

# Phase 1: Orchestrator Delegation & Specialist Roster
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase1_orchestrator.py -v

# Phase 2: Task System & Projects ORM
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase2_task_system.py -v

# Phase 3: Background Scheduler & Polling Loop
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase3_scheduler.py -v

# Phase 4: Telegram Webhook & Formatter
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase4_telegram.py -v

# Phase 5: Google Workspace (Calendar, Gmail, Drive)
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase5_workspace.py -v

# Phase 6: Executive Morning Briefing Synthesis
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase6_briefing.py -v

# Phase 7: Financial Tracker & Currency Normalization
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase7_finance.py -v

# Phase 8: Research & Daily News Digest
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase8_research.py -v

# Phase 9: Market Intelligence & Watchlists
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase9_market.py -v

# Phase 10: Multi-Platform Content Creation
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase10_content.py -v

# Phase 11: Business & CSV Analytics
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase11_analytics.py -v

# Phase 12: Travel Planning & Itineraries
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase12_travel.py -v

# Phase 13: Autonomous Proactive Event Triggers
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase13_autonomous.py -v

# Phase 14: FastAPI Operations Dashboard APIs
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase14_dashboard.py -v

# Phase 15: Evaluation & Reliability Suite
PYTHONPATH=. DATABASE_URL="" SQLITE_DB_PATH=":memory:" python3 -m unittest pa_agent/tests/test_phase15_evaluation.py -v
```

---

### Test Suite Breakdown Matrix

| Test Module File | Test Focus & Verification | Test Count |
| :--- | :--- | :--- |
| `test_phase0_bootstrap.py` | Agent module imports and root initialization | 1 |
| `test_phase1_orchestrator.py` | 10 sub-agents registered to orchestrator | 1 |
| `test_phase2_task_system.py` | Task CRUD, status updates, priority filtering | 6 |
| `test_phase3_scheduler.py` | Reminder scheduling, thread start/stop lifecycle | 5 |
| `test_phase4_telegram.py` | Webhook message handling, user mapping | 5 |
| `test_phase5_workspace.py` | Mocked Gmail, Calendar events, Drive search | 6 |
| `test_phase6_briefing.py` | Executive morning briefing synthesis & delivery | 3 |
| `test_phase7_finance.py` | Income/expense logging, balance calculations | 7 |
| `test_phase8_research.py` | Web scraping, topic preferences, news digests | 5 |
| `test_phase9_market.py` | Yahoo Finance mock calculations, watchlists | 6 |
| `test_phase10_content.py` | LinkedIn posts, X threads, Medium articles, edits | 7 |
| `test_phase11_analytics.py` | CSV loading, mathematical average/totals | 6 |
| `test_phase12_travel.py` | 5-day itineraries, flight/hotel research, trip sync | 5 |
| `test_phase13_autonomous.py` | Overdue task alerts, market volatility triggers | 7 |
| `test_phase14_dashboard.py` | Overview, tasks, approvals, run logs FastAPI APIs | 6 |
| `test_phase15_evaluation.py` | End-to-end routing, state consistency, safety checks | 6 |
| **TOTAL** | **Full System Verification** | **101 tests** |

---

## Running Locally

### 1. Operations Dashboard

Starts the FastAPI Activity Dashboard on port `8000`:

```bash
cd /home/zackmendel/projects/google_adk/002_adk_hackathon
uvicorn pa_agent.dashboard_app:app --host 0.0.0.0 --port 8000
```
Open **[http://localhost:8000](http://localhost:8000)** in your browser.

### 2. ADK Web Interface

Starts the Google ADK Agent Developer Web UI on port `8001`:

```bash
cd /home/zackmendel/projects/google_adk/002_adk_hackathon/pa_agent
adk web --port 8001
```
Open **[http://localhost:8001](http://localhost:8001)** in your browser.

---

## Google Cloud Run Deployment

Deploy the `pa_agent` container payload to GCP Cloud Run:

```bash
cd /home/zackmendel/projects/google_adk/002_adk_hackathon
gcloud run deploy pa-agent \
  --source . \
  --project adk-workspace-agent \
  --region us-central1 \
  --allow-unauthenticated \
  --quiet
```

---

## Telegram Bot Integration

To bind Telegram to your Cloud Run deployment:

```bash
curl -X POST https://pa-agent-135768620713.us-central1.run.app/api/telegram-webhook/setup
```

Send any query directly to your Telegram bot (e.g. `"What are my tasks?"`, `"Write a LinkedIn post about AI"`, `"Summarize my emails"`), and the bot will reply with rich, formatted HTML responses!
