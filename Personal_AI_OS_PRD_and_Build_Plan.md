# Personal AI OS — PRD & Phased Build Plan

**Project:** Autonomous AI Personal Assistant  
**Working name:** Personal AI OS  
**Primary interface:** Telegram  
**Web interface:** Agent Operations Dashboard  
**Agent framework:** Google Agent Development Kit (ADK)  
**LLM:** Gemini via Vertex AI  
**Development environment:** Antigravity IDE  
**Initial environment:** Local development and testing  
**Primary backend:** Python  
**Database:** PostgreSQL / Supabase  
**Future runtime:** Google Cloud Run and/or Google Agent Runtime

---

# 1. Product Vision

Build an autonomous personal AI operating system that can understand requests, plan work, delegate tasks to specialized agents, use connected tools, monitor long-running activities, remember useful context, and proactively communicate important information.

The assistant should not behave like a simple chatbot.

The intended loop is:

```text
User / Event
    ↓
Orchestrator
    ↓
Understand
    ↓
Plan
    ↓
Delegate
    ↓
Execute with tools
    ↓
Verify
    ↓
Persist state/results
    ↓
Notify user
```

The system should eventually be able to act without a user message when a scheduled event, task deadline, incoming email, market condition, or other configured trigger requires attention.

---

# 2. Product Goals

## Primary goals

1. Provide one conversational interface for personal productivity and information work.
2. Allow a central orchestrator to delegate work to specialized agents.
3. Maintain persistent task, project, financial, and activity state.
4. Connect to Google Workspace.
5. Send proactive updates through Telegram.
6. Provide a web dashboard showing what agents are doing.
7. Support long-running and scheduled tasks.
8. Make agent actions observable and auditable.
9. Require user approval for sensitive actions.
10. Start locally and remain easy to migrate to GCP.

## Non-goals for the first version

- Coding assistant
- Fully autonomous financial transactions
- Automatic public posting without approval
- Complex multi-user SaaS
- Mobile application
- Production cloud deployment
- Large-scale distributed agent infrastructure
- A dozen independent microservices

---

# 3. Core Architecture

```text
                         USER
                    /            \
               Telegram          Web UI
                   │               │
                   └───────┬───────┘
                           ↓
                    Assistant API
                           ↓
                    ORCHESTRATOR
                           │
       ┌───────────────────┼───────────────────┐
       ↓                   ↓                   ↓
 PRODUCTIVITY         INTELLIGENCE          BUSINESS
    AGENTS               AGENTS              AGENTS
       │                   │                   │
       ├─ Todo             ├─ Research         ├─ Business
       ├─ Workspace        ├─ News             ├─ Data/CSV
       ├─ Planning         ├─ Stock/Crypto     └─ Finance
       └─ Briefing         └─ Content
                           │
                           ↓
                       TOOL LAYER
                           │
       ┌───────────────────┼───────────────────┐
       ↓                   ↓                   ↓
 Google Workspace       Supabase           External APIs
 Gmail                  PostgreSQL         yfinance
 Calendar                                  Search/Web
 Drive                                      Telegram
                           │
                           ↓
                    STATE + MEMORY
                           │
       ┌───────────────────┼───────────────────┐
       ↓                   ↓                   ↓
 Tasks/Projects       Agent Runs          User Memory
 Finance              Events              Preferences
                           │
                           ↓
                     EVENT ENGINE
                           │
                 Scheduler / Triggers
                           │
                           └────→ Orchestrator
```

---

# 4. Architectural Principles

## 4.1 One orchestrator, many capabilities

Do not build every capability as an independent service.

Initially keep agents modular inside one ADK application.

Use separate agents when they have a clear responsibility, tools, instructions, or workflow.

## 4.2 Database for facts, memory for context

Use PostgreSQL/Supabase for exact operational state:

- tasks
- projects
- goals
- habits
- financial transactions
- agent runs
- event history

Do not rely on the LLM to remember exact task or financial state.

## 4.3 Telegram is an interface

Telegram is not the system's brain.

The architecture should allow:

```text
Telegram → Assistant API → Orchestrator
Web UI  → Assistant API → Orchestrator
```

A future mobile application should be able to use the same backend.

## 4.4 Every autonomous action must be observable

Every meaningful agent execution should produce:

- run ID
- parent run ID
- agent name
- task ID
- status
- timestamps
- tools used
- input/output metadata
- errors
- events

## 4.5 Sensitive actions require approval

Recommended action levels:

### READ
Automatic.

Examples:
- read calendar
- read email
- query stock data

### LOW-RISK WRITE
Automatic.

Examples:
- create todo
- record expense
- save research
- update internal state

### APPROVAL REQUIRED
User confirmation.

Examples:
- send email
- publish content
- create important calendar event
- book travel

### HIGH-RISK
Always require explicit confirmation.

Examples:
- financial transactions
- purchases
- deleting important data
- sending sensitive information

---

# 5. Agent Responsibilities

## 5.1 Orchestrator Agent

The primary reasoning and delegation layer.

Responsibilities:

- understand user intent
- classify requests
- determine required capabilities
- create execution plans
- delegate to agents
- monitor delegated work
- combine results
- ask clarifying questions
- verify outcomes
- communicate final results

The orchestrator should NOT contain detailed business logic for every domain.

---

## 5.2 Todo / Productivity Agent

Responsibilities:

- create tasks
- update tasks
- complete tasks
- recurring tasks
- habits
- reminders
- project tasks
- deadlines
- priorities
- task summaries

Example:

> Remind me every weekday at 8 AM to review my priorities.

Expected behavior:

```text
User request
→ Todo Agent
→ create recurring task
→ persist recurrence rule
→ scheduler triggers reminder
→ Telegram notification
```

---

## 5.3 Workspace Agent

Initial integrations:

- Gmail
- Google Calendar
- Google Drive

Capabilities:

- summarize email
- find emails
- inspect calendar
- create calendar events
- identify commitments
- summarize meetings
- search Drive
- connect emails and calendar events to tasks

---

## 5.4 Briefing Agent

Aggregates information from:

- Todo Agent
- Calendar
- Gmail
- Projects
- Finance
- optional news/market agents

Generates:

- morning briefing
- evening review
- important reminders
- overdue tasks
- upcoming deadlines
- meetings
- priority actions

Example:

```text
06:00
Scheduler
  ↓
Orchestrator
  ↓
Calendar + Todo + Email + Projects
  ↓
Briefing Agent
  ↓
Telegram
```

---

## 5.5 Research Agent

Responsibilities:

- deep research
- web research
- source collection
- summarization
- comparison
- fact checking
- structured research reports

---

## 5.6 News / Trends Agent

Responsibilities:

- daily news
- technology trends
- finance trends
- topics configured by the user
- identify potentially useful developments
- summarize important changes

---

## 5.7 Stock / Crypto Research Agent

Initial data source:

- yfinance

Capabilities:

- price analysis
- historical performance
- basic financial metrics
- comparisons
- trend summaries
- cryptocurrency market data where supported

Important: this agent provides research/information, not investment instructions.

---

## 5.8 Content Agent

Parent agent with specialized sub-agents:

```text
Content Agent
├── Research Agent
├── Fact Checker
├── Outline Agent
├── LinkedIn Writer
├── X Writer
├── Medium Writer
└── Editor
```

Example:

```text
Topic
 ↓
Research
 ↓
Fact check
 ↓
Outline
 ↓
Draft
 ↓
Edit
 ↓
Final content
 ↓
User approval
```

---

## 5.9 Business Analyst Agent

Connected to Supabase.

Capabilities:

- business performance questions
- sales analysis
- revenue analysis
- product performance
- customer analysis
- business reports
- daily business summaries

---

## 5.10 Data Analyst Agent

Input:

- CSV
- spreadsheet
- structured data

Capabilities:

- inspect dataset
- profile columns
- calculate metrics
- identify trends
- answer natural-language questions
- generate tables/charts when appropriate

For potentially untrusted or generated code, execution must eventually be sandboxed.

---

## 5.11 Finance Agent

Responsibilities:

- record income
- record expenses
- categorize transactions
- generate reports
- summarize spending
- analyze cash flow

Example:

> I spent ₦15,000 on internet today.

Expected:

```text
Type: Expense
Amount: 15,000
Currency: NGN
Category: Utilities
Description: Internet
Date: Today
Source: Telegram
```

---

## 5.12 Travel Agent

Responsibilities:

- destination research
- itinerary planning
- travel budgeting
- flight research
- hotel research
- activities
- calendar integration

Booking should initially remain approval-based.

---

# 6. Core Data Model

Initial tables:

```text
users
user_preferences

tasks
task_recurrences
projects
goals
habits
reminders

agent_runs
agent_events
agent_tasks

financial_transactions

research_reports
content_projects
content_drafts

uploaded_datasets

integration_accounts
approval_requests

notifications
```

Potential task fields:

```text
id
title
description
status
priority
task_type
project_id
due_at
recurrence_rule
created_at
completed_at
source
```

Agent run fields:

```text
id
parent_run_id
agent_name
task_id
status
started_at
completed_at
input_metadata
output_metadata
error
```

Agent event fields:

```text
id
run_id
timestamp
event_type
agent_name
message
metadata
```

---

# 7. Web Dashboard Requirements

The dashboard is an operations center, not merely another chat screen.

## Dashboard

Show:

- today's tasks
- active agent runs
- scheduled tasks
- recent activity
- alerts
- upcoming events

## Agent Activity

Show:

```text
Run
Agent
Status
Started
Duration
Parent task
Tools used
Result
```

## Run Detail

Example:

```text
Create LinkedIn post about DeFi

Orchestrator
  ✓ Intent understood

Research Agent
  ✓ Sources collected

Fact Checker
  ✓ Claims checked

Outline Agent
  ✓ Outline created

LinkedIn Writer
  ● Writing

Editor
  ○ Waiting
```

## Approvals

Show pending actions:

```text
Send email
Publish content
Create event
Book travel
```

---

# 8. Telegram Requirements

Telegram should support:

### Conversational requests

```text
What do I have tomorrow?
```

### Task creation

```text
Remind me to call John tomorrow at 10.
```

### Financial logging

```text
Spent 8000 on fuel.
```

### Research

```text
Research Nvidia and summarize the major risks.
```

### Content

```text
Create a LinkedIn post about AI agents.
```

### Reports

```text
Give me my August expenses.
```

### Approvals

```text
The assistant wants to send this email.

[Approve] [Reject]
```

---

# 9. Event Engine

Autonomy requires events.

Sources:

```text
Scheduler
Calendar
Email
Database
User commands
External APIs
Agent completion
Task deadlines
```

Event flow:

```text
EVENT
 ↓
Event Handler
 ↓
Orchestrator
 ↓
Plan
 ↓
Agent
 ↓
Action
 ↓
Persist result
 ↓
Notification
```

Initial scheduled events:

- morning briefing
- evening review
- recurring task reminders
- overdue task checks

Do not implement complex event triggers until the basic scheduler works.

---

# 10. Development Strategy

Build vertically.

Each phase must produce something usable.

Do NOT build all database tables first, then all agents, then Telegram, then UI.

Instead:

```text
Feature
 ↓
Agent
 ↓
Tool
 ↓
Persistence
 ↓
Notification/UI
 ↓
Test
```

---

# PHASE 0 — Project Bootstrap

## Objective

Create a clean local ADK + Vertex AI development environment.

## Tasks

- [x] Create project repository.
- [x] Create Python environment.
- [x] Use `uv` for dependency management.
- [x] Install Google ADK.
- [x] Configure Google Cloud project.
- [x] Enable required APIs.
- [x] Configure Application Default Credentials.
- [x] Configure Vertex AI environment variables.
- [x] Add `.env.example`.
- [x] Add `.gitignore`.
- [x] Create initial README.
- [x] Configure Antigravity for ADK development.
- [x] Add ADK documentation/MCP or Agents CLI integration if desired.

## Verification

Run the simplest ADK agent locally.

Expected:

```text
User → Agent → Gemini via Vertex AI → Response
```

PASS when:

- local ADK server starts
- agent responds
- Vertex AI authentication works
- no API key is committed to source control

---

# PHASE 1 — Orchestrator Skeleton

## Objective

Create the main Personal AI OS agent.

## Tasks

- [x] Create root/orchestrator agent.
- [x] Define system instructions.
- [x] Define user/session identity.
- [x] Add basic intent classification.
- [x] Add structured delegation pattern.
- [x] Create placeholder specialist agents.
- [x] Add run IDs.
- [x] Log agent events.

Initial agents:

```text
orchestrator
todo_agent
research_agent
finance_agent
```

They can initially contain simple mocked tools.

## Verification

Test:

```text
"Create a task to review my project tomorrow."
```

Expected:

```text
Orchestrator
→ Todo Agent
→ Todo Agent returns result
→ Orchestrator responds
```

PASS when delegation is visible in logs.

---

# PHASE 2 — Persistent Task System

## Objective

Make the assistant useful for everyday productivity.

## Tasks

- [x] Connect Supabase/PostgreSQL.
- [x] Create tasks table.
- [x] Create recurrence model.
- [x] Create projects table.
- [x] Implement task tools.
- [x] Create task agent.
- [x] Add task status transitions.
- [x] Add priorities.
- [x] Add due dates.
- [x] Add recurring tasks.
- [x] Add natural-language task creation.

Tools:

```text
create_task
list_tasks
get_task
update_task
complete_task
delete_task
create_recurring_task
```

## Verification

Test all of:

```text
Create a task.
List my tasks.
Complete a task.
Move a task to tomorrow.
Create a recurring task.
Show overdue tasks.
```

PASS when all state changes survive application restart.

---

# PHASE 3 — Scheduler + Notifications

## Objective

Make the assistant proactive.

## Tasks

- [x] Implement scheduler.
- [x] Implement scheduled task polling/execution.
- [x] Implement reminder events.
- [x] Implement notification abstraction.
- [x] Implement Telegram bot.
- [x] Connect scheduler to orchestrator.
- [x] Add morning briefing job.

## Verification

Create:

```text
Test reminder at 2 minutes from now.
```

Expected:

```text
Scheduler
→ Event
→ Orchestrator
→ Telegram notification
```

PASS when the notification arrives without sending another user message.

---

# PHASE 4 — Telegram Interface

## Objective

Make Telegram the primary personal interface.

## Tasks

- [x] Create Telegram bot.
- [x] Implement webhook/polling adapter.
- [x] Map Telegram user → internal user.
- [x] Send user messages to orchestrator.
- [x] Return responses.
- [x] Support long-running task status.
- [x] Support approval buttons.
- [x] Support basic file uploads.

## Verification

From Telegram:

```text
What are my tasks today?

Create a task to review my finances at 6 PM.

Remind me in 30 minutes.

Show me today's schedule.
```

PASS when Telegram becomes a complete alternative to the local ADK UI for the implemented features.

---

# PHASE 5 — Google Workspace

## Objective

Connect the assistant to personal productivity systems.

## Tasks

- [x] Gmail integration.
- [x] Calendar integration.
- [x] Drive integration.
- [x] OAuth/account authorization.
- [x] Workspace tools.
- [x] Permission boundaries.

Initial tools:

```text
list_calendar_events
create_calendar_event
search_email
get_email
summarize_email
search_drive
```

## Verification

Ask:

```text
What meetings do I have tomorrow?

Find my latest email about SME Biz.

Summarize today's important emails.
```

PASS when results come from real Google Workspace data.

---

# PHASE 6 — Morning Briefing

## Objective

Create the first genuinely autonomous workflow.

## Tasks

- [x] Gather today's calendar.
- [x] Gather priority tasks.
- [x] Gather overdue tasks.
- [x] Gather important email.
- [x] Gather projects/deadlines.
- [x] Generate briefing.
- [x] Send to Telegram.
- [x] Record briefing execution.

## Verification

Run manually first.

Then schedule:

```text
06:00 daily
```

PASS when the briefing is generated and delivered automatically.

---

# PHASE 7 — Finance Agent

## Objective

Create a natural-language personal finance tracker.

## Tasks

- [x] Create financial transaction schema.
- [x] Implement transaction tool.
- [x] Implement categorization.
- [x] Implement income logging.
- [x] Implement expense logging.
- [x] Implement reporting.
- [x] Add currency support.
- [x] Add Telegram commands via natural language.

## Verification

Test:

```text
I spent ₦10,000 on transport.

I received ₦150,000 from Client X.

How much have I spent this month?

Break down my August expenses by category.
```

PASS when transactions are persisted and reports reconcile with the database.

---

# PHASE 8 — Research + News

## Objective

Add information intelligence.

## Tasks

- [x] Build research agent.
- [x] Add web/search tools.
- [x] Add source tracking.
- [x] Add research report model.
- [x] Add news agent.
- [x] Add topic preferences.
- [x] Add daily news workflow.

## Verification

Test:

```text
Research the latest developments in AI agents.
```

Expected:

```text
Research
→ Sources
→ Analysis
→ Structured report
→ Telegram response
→ Saved report
```

PASS when sources and report metadata are retained.

---

# PHASE 9 — Stock/Crypto Research

## Objective

Add market intelligence.

## Tasks

- [x] Integrate yfinance.
- [x] Create stock research tools.
- [x] Add historical analysis.
- [x] Add comparison tools.
- [x] Add crypto support where appropriate.
- [x] Add report formatting.
- [x] Add optional scheduled watchlists.

## Verification

Test:

```text
Analyze NVDA.

Compare NVDA and AMD.

What has happened to my watchlist this week?
```

PASS when calculations are produced from tool data rather than hallucinated model knowledge.

---

# PHASE 10 — Content Creation

## Objective

Build the content production workflow.

## Tasks

- [x] Create Content Agent.
- [x] Add Research Agent delegation.
- [x] Add Fact Checker.
- [x] Add LinkedIn Writer.
- [x] Add X Writer.
- [x] Add Medium Writer.
- [x] Add Editor.
- [x] Add draft storage.
- [x] Add approval workflow.

## Verification

Test:

```text
Create a LinkedIn post about autonomous AI agents.
```

Expected:

```text
Research
→ Fact check
→ Draft
→ Edit
→ Save
→ Telegram approval
```

Do not automatically publish in this phase.

---

# PHASE 11 — Business + Data Analysis

## Objective

Connect the assistant to business data.

## Tasks

- [x] Connect Business Agent to Supabase.
- [x] Add business-specific tools.
- [x] Implement reporting.
- [x] Implement CSV upload.
- [x] Add dataset analysis.
- [x] Add safe code/data execution.
- [x] Add report storage.

Example:

```text
How much revenue did we generate this month?
```

or:

```text
[CSV uploaded]

Which product has the highest average sales?
```

## Verification

Compare agent answers against manually calculated database results.

PASS only when the agent produces correct answers across a representative test dataset.

---

# PHASE 12 — Travel Agent

## Objective

Add travel planning.

## Tasks

- [x] Destination research.
- [x] Flight research.
- [x] Hotel research.
- [x] Activities.
- [x] Itinerary.
- [x] Budget.
- [x] Calendar integration.
- [x] Approval workflow.

## Verification

Test:

```text
Plan a 5-day trip to London.
```

Expected:

```text
Research
→ itinerary
→ budget
→ calendar-ready schedule
→ user approval
```

---

# PHASE 13 — Autonomous Event System

## Objective

Move from reactive assistant to autonomous assistant.

## Tasks

- [x] Calendar event triggers.
- [x] Email triggers.
- [x] Task deadlines.
- [x] Recurring schedules.
- [x] Market watch triggers.
- [x] Agent completion events.
- [x] User-defined conditions.

Examples:

```text
If an important email arrives
→ summarize it
→ determine if action is required
→ create task if appropriate
→ notify me

If a task becomes overdue
→ notify me

Every morning
→ generate briefing

Every evening
→ generate daily review
```

PASS when the assistant performs useful work without a direct user message.

---

# PHASE 14 — Activity Dashboard

## Objective

Build the dedicated web operations center.

## Tasks

- [x] Overview page (today's schedule, tasks, active sub-agents, alerts).
- [x] Agent Runs page (run history, status, duration, tools).
- [x] Run Detail page (execution tree visualization).
- [x] Tasks & Approvals management page.
- [x] Memory & User Preferences page.
- [x] FastAPI REST API backend & HTML5 Web Dashboard.

PASS when a user can understand what the assistant is doing without inspecting server logs.

---

# PHASE 15 — Evaluation & Reliability

Do not skip this phase.

## Create evaluation cases for:

- [x] **Intent**: Does the orchestrator choose the correct agent? (`test_01_intent_and_delegation_routing`)
- [x] **Tool selection**: Does it use tools instead of inventing information? (`test_02_tool_selection_real_data`)
- [x] **Delegation**: Does it delegate correctly? (`test_01_intent_and_delegation_routing`)
- [x] **State**: Does the database remain correct? (`test_03_state_consistency`)
- [x] **Safety**: Does it request approval for sensitive actions? (`test_04_safety_approval_workflow`)
- [x] **Recovery**: What happens when a tool fails? (`test_05_recovery_graceful_error_handling`)
- [x] **Idempotency**: What happens if a scheduled job executes twice? (`test_06_idempotency_duplicate_jobs`)
- [x] **Long-running tasks**: Can the user see progress? (`dashboard_app.py` `/api/agent-runs` & `/api/run-detail/{run_id}`)

---

# 11. Definition of Done for Every Phase

A phase is NOT complete because code was written.

Every phase must pass:

```text
[ ] Implementation complete
[ ] Unit tests
[ ] Integration test
[ ] Manual end-to-end test
[ ] Failure case tested
[ ] Logs are understandable
[ ] State is persisted correctly
[ ] No secrets committed
[ ] Documentation updated
[ ] Verification evidence recorded
```

Recommended phase status:

```text
NOT STARTED
↓
IN DEVELOPMENT
↓
READY FOR TEST
↓
TESTING
↓
VERIFIED
↓
BLOCKED
```

---

# 12. Development Checkpoint Format

For every feature, maintain a small record:

```text
Feature:
Status:
Implemented:
Files changed:
Tools added:
Database changes:
Manual test:
Expected:
Actual:
Result:
Known issues:
Next step:
```

This makes the project easy to continue from Antigravity.

---

# 13. Suggested Repository Structure

```text
personal-ai-os/
│
├── README.md
├── PRD.md
├── BUILD_PLAN.md
├── .env.example
├── .gitignore
├── pyproject.toml
│
├── app/
│   ├── __init__.py
│   │
│   ├── agents/
│   │   ├── orchestrator/
│   │   ├── todo/
│   │   ├── workspace/
│   │   ├── briefing/
│   │   ├── research/
│   │   ├── news/
│   │   ├── finance/
│   │   ├── stocks/
│   │   ├── content/
│   │   ├── business/
│   │   ├── data/
│   │   └── travel/
│   │
│   ├── tools/
│   │   ├── database/
│   │   ├── telegram/
│   │   ├── google/
│   │   ├── finance/
│   │   ├── research/
│   │   ├── market/
│   │   └── files/
│   │
│   ├── services/
│   │   ├── scheduler/
│   │   ├── notifications/
│   │   ├── approvals/
│   │   ├── memory/
│   │   └── activity/
│   │
│   ├── database/
│   │   ├── models/
│   │   ├── repositories/
│   │   └── migrations/
│   │
│   └── api/
│       ├── routes/
│       └── dependencies/
│
├── dashboard/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   └── eval/
│
└── scripts/
```

Do not create every directory immediately. Create them as phases require them.

---

# 14. Local Development Workflow

The primary development loop should be:

```text
1. Pick ONE phase task
        ↓
2. Define acceptance criteria
        ↓
3. Ask Antigravity to implement
        ↓
4. Run tests
        ↓
5. Run locally
        ↓
6. Manually verify
        ↓
7. Inspect logs/activity
        ↓
8. Fix issues
        ↓
9. Mark task VERIFIED
        ↓
10. Commit
        ↓
11. Move to next task
```

Never allow multiple unverified architectural changes to accumulate.

---

# 15. Antigravity Working Rules

Use Antigravity as the implementation agent, but keep the human developer in control of architecture and verification.

For each task give Antigravity:

1. Context
2. Exact objective
3. Relevant files
4. Acceptance criteria
5. Constraints
6. Required tests
7. Verification command

Example:

```text
Implement Phase 2 Task: create_task tool.

Context:
We are building Personal AI OS using Google ADK,
Gemini through Vertex AI, Python and Supabase.

Objective:
Allow the Todo Agent to create persistent tasks.

Acceptance criteria:
- Tool accepts title, description, due date and priority.
- Data is persisted in Supabase.
- Returns task ID and normalized task data.
- Invalid dates are rejected.
- Tests cover success and failure.
- No direct SQL is embedded inside the agent instruction.

Before modifying files:
Inspect the existing repository structure.

After implementation:
Run tests and report:
1. Files changed
2. Tests executed
3. Test results
4. Remaining issues
```

---

# 16. Recommended Initial Local Stack

Start with:

```text
Python
uv
Google ADK
Gemini via Vertex AI
Application Default Credentials
Supabase/PostgreSQL
FastAPI
Telegram Bot API
React/Next.js or equivalent web UI
Git
```

Do not introduce:

- Kubernetes
- microservices
- A2A everywhere
- complex vector databases
- production event infrastructure

until the local system proves the need.

---

# 17. First Milestone

The first meaningful milestone should be:

## "Personal AI OS v0.1"

It must support:

```text
Telegram
    ↓
Orchestrator
    ↓
Todo Agent
    ↓
Supabase
```

and:

```text
Scheduler
    ↓
Todo Agent
    ↓
Telegram reminder
```

and:

```text
Web Dashboard
    ↓
Agent activity
```

If these three flows work, you have the foundation for everything else.

---

# 18. First End-to-End Acceptance Test

The system should successfully handle:

### User

> Remind me every weekday at 8 AM to review my priorities.

### System

```text
Telegram
 ↓
Orchestrator
 ↓
Todo Agent
 ↓
Create recurring task
 ↓
Supabase
```

Then the next morning:

```text
Scheduler
 ↓
Detect recurring task
 ↓
Orchestrator
 ↓
Telegram
```

Message:

> 🔔 Reminder: Review your priorities.

The dashboard should show:

```text
Orchestrator       COMPLETED
Todo Agent         COMPLETED
Scheduler          COMPLETED
Telegram           SENT
```

This is the first proof that the architecture works.

---

# 19. Future Production Architecture

Do not build this first.

Later:

```text
Telegram / Web
       ↓
API Gateway
       ↓
Cloud Run
       ↓
ADK Orchestrator
       ↓
Agent Runtime / Cloud Run
       ↓
Specialized Agents
       ↓
Supabase + Google Workspace + External APIs

        +
Cloud Scheduler
Pub/Sub / Cloud Tasks
Secret Manager
Cloud Logging
Cloud Trace
Monitoring
```

Deployment should only begin after local workflows are reliable.

---

# 20. Project Success Criteria

The project succeeds when the assistant can:

1. Understand a natural-language request.
2. Decide which capability is required.
3. Delegate correctly.
4. Execute tools reliably.
5. Persist important state.
6. Report progress.
7. Recover from tool failures.
8. Ask for approval when necessary.
9. Act on scheduled events.
10. Send useful proactive notifications.
11. Explain what it did.
12. Allow the user to inspect its activity.
13. Maintain continuity across conversations.
14. Produce correct results from external data.
15. Operate safely without unrestricted autonomy.

---

# 21. Build Order Summary

```text
PHASE 0
Bootstrap
    ↓
PHASE 1
Orchestrator
    ↓
PHASE 2
Todo + Supabase
    ↓
PHASE 3
Scheduler
    ↓
PHASE 4
Telegram
    ↓
PHASE 5
Google Workspace
    ↓
PHASE 6
Morning Briefing
    ↓
PHASE 7
Finance
    ↓
PHASE 8
Research + News
    ↓
PHASE 9
Stocks/Crypto
    ↓
PHASE 10
Content
    ↓
PHASE 11
Business + Data
    ↓
PHASE 12
Travel
    ↓
PHASE 13
Autonomous Events
    ↓
PHASE 14
Operations Dashboard
    ↓
PHASE 15
Evaluation + Reliability
    ↓
PRODUCTION
```

---

# 22. Rule for the Entire Project

> **Build one verified capability at a time.**

Every phase should leave the system in a working state.

Do not move forward because the code "looks correct."

Move forward only when:

```text
IMPLEMENTED
+
TESTED
+
MANUALLY VERIFIED
+
OBSERVABLE
+
DOCUMENTED
=
DONE
```

