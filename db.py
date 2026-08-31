"""Database Models & Connection Setup for Personal AI OS using SQLAlchemy (Supabase / SQLite Fallback)."""

import enum
import os
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum as SQLEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

load_dotenv()

Base = declarative_base()


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class RecurrenceFrequency(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="active")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="pending", nullable=False)
    priority = Column(String(50), default="medium", nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=True)
    is_recurring = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="tasks")
    recurrence = relationship("TaskRecurrence", back_populates="task", uselist=False, cascade="all, delete-orphan")


class TaskRecurrence(Base):
    __tablename__ = "task_recurrences"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=False, unique=True)
    frequency = Column(String(50), nullable=False, default="weekly")
    interval = Column(String(50), default="1")
    next_due_date = Column(DateTime(timezone=True), nullable=True)

    task = relationship("Task", back_populates="recurrence")


class Reminder(Base):
    """Persistent reminder events for the scheduler (Phase 3)."""
    __tablename__ = "reminders"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    message = Column(Text, nullable=False)
    trigger_time = Column(DateTime, nullable=False)
    status = Column(String(50), default="pending")  # pending | fired | cancelled
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class BriefingLog(Base):
    """Log of delivered morning briefings (Phase 3)."""
    __tablename__ = "briefing_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(255), nullable=False, default="default")
    briefing_content = Column(Text, nullable=False)
    delivered_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    status = Column(String(50), default="delivered")


class Approval(Base):
    """Approval requests for actions requiring user confirmation (Phase 3)."""
    __tablename__ = "approvals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    action_type = Column(String(100), nullable=False)
    payload = Column(JSON, nullable=True)  # JSONB on PostgreSQL, JSON on SQLite
    status = Column(String(50), default="pending")  # pending | approved | rejected
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class UserMapping(Base):
    """Maps external platform identities (Telegram) to internal user IDs (Phase 4)."""
    __tablename__ = "user_mappings"

    telegram_user_id = Column(String(100), primary_key=True)
    username = Column(String(100), nullable=True)
    internal_user_id = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Transaction(Base):
    """Financial transactions (income/expense) for Personal Finance (Phase 7)."""
    __tablename__ = "financial_transactions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    amount = Column(Float, nullable=False)
    type = Column(String(20), nullable=False)  # income | expense
    category = Column(String(100), nullable=False, default="general")
    description = Column(Text, nullable=False)
    currency = Column(String(10), nullable=False, default="NGN")
    date = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ResearchReport(Base):
    """Structured research reports with sources and findings (Phase 8)."""
    __tablename__ = "research_reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    topic = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=True)  # List of {title, url, snippet}
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TopicPreference(Base):
    """User monitored topics for research and daily news synthesis (Phase 8)."""
    __tablename__ = "topic_preferences"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    topic = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class WatchlistItem(Base):
    """User monitored stock and crypto symbols (Phase 9)."""
    __tablename__ = "watchlists"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    symbol = Column(String(50), nullable=False)
    asset_type = Column(String(20), default="stock")  # stock | crypto | etf | index
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ContentDraft(Base):
    """Multi-platform content drafts and publication approvals (Phase 10)."""
    __tablename__ = "content_drafts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    platform = Column(String(50), nullable=False)  # linkedin | x | medium | newsletter
    topic = Column(String(255), nullable=False)
    title = Column(String(255), nullable=True)
    content = Column(Text, nullable=False)
    fact_check_status = Column(String(50), default="verified")  # verified | unverified | flagged
    fact_check_notes = Column(Text, nullable=True)
    status = Column(String(50), default="draft")  # draft | pending_approval | approved | rejected
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class DatasetRecord(Base):
    """Ingested tabular datasets and schema metadata (Phase 11)."""
    __tablename__ = "dataset_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=True)
    row_count = Column(Integer, default=0)
    columns = Column(JSON, nullable=True)  # List of column names
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class BusinessReport(Base):
    """Generated business intelligence and data analytics reports (Phase 11)."""
    __tablename__ = "business_reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    title = Column(String(255), nullable=False)
    query = Column(Text, nullable=False)
    summary = Column(Text, nullable=False)
    metrics = Column(JSON, nullable=True)  # Key numerical metrics
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TripItinerary(Base):
    """Structured travel plans, itineraries, and budgets (Phase 12)."""
    __tablename__ = "trip_itineraries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    destination = Column(String(255), nullable=False)
    duration_days = Column(Integer, default=1)
    start_date = Column(String(50), nullable=True)
    budget_total = Column(Float, default=0.0)
    currency = Column(String(10), default="USD")
    flight_details = Column(JSON, nullable=True)
    hotel_details = Column(JSON, nullable=True)
    daily_schedule = Column(JSON, nullable=True)  # List of {day, title, activities}
    status = Column(String(50), default="draft")  # draft | pending_approval | approved
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AgentRunRecord(Base):
    """Execution traces, durations, and tool call execution trees for Activity Dashboard (Phase 14)."""
    __tablename__ = "agent_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), nullable=False, default="default")
    agent_name = Column(String(100), nullable=False)
    query = Column(Text, nullable=False)
    status = Column(String(50), default="completed")  # running | completed | error
    duration_ms = Column(Integer, default=0)
    tools_used = Column(JSON, nullable=True)  # List of tool names
    execution_steps = Column(JSON, nullable=True)  # Hierarchical execution tree steps
    result_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


from sqlalchemy.pool import StaticPool

def get_db_url() -> str:
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        if db_url.startswith("postgresql://"):
            return db_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return db_url
    db_path = os.getenv("SQLITE_DB_PATH", os.path.join(os.path.dirname(__file__), "tasks.db"))
    return f"sqlite:///{db_path}"


def create_db_engine():
    url = get_db_url()
    if ":memory:" in url:
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    return create_engine(url, pool_pre_ping=True)


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initializes database schema tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Context manager / generator for database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


init_db()
