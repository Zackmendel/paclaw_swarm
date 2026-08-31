"""Task management tools using SQLAlchemy ORM (Phase 2)."""

import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from pa_agent.db import SessionLocal, Task, TaskRecurrence, Project


def parse_date(date_str: Optional[str]) -> Optional[datetime]:
    """Parses date string into datetime object."""
    if not date_str:
        return None
    try:
        if date_str.endswith("Z"):
            date_str = date_str[:-1] + "+00:00"
        return datetime.fromisoformat(date_str)
    except Exception:
        return None


def create_task(title: str, description: Optional[str] = None, priority: str = "medium", due_date: Optional[str] = None, project_id: Optional[str] = None) -> Dict:
    """Creates a new task in the database."""
    session = SessionLocal()
    try:
        task = Task(
            id=str(uuid.uuid4()),
            title=title,
            description=description,
            status="pending",
            priority=priority,
            due_date=parse_date(due_date),
            project_id=project_id,
            is_recurring=False,
        )
        session.add(task)
        session.commit()
        session.refresh(task)
        return {
            "status": "success",
            "task": {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "due_date": task.due_date.isoformat() if task.due_date else None,
                "project_id": task.project_id,
            },
        }
    finally:
        session.close()


def list_tasks(status: Optional[str] = None) -> List[Dict]:
    """Lists all tasks from the database."""
    session = SessionLocal()
    try:
        query = session.query(Task)
        if status and status != "all":
            query = query.filter(Task.status == status)
        tasks = query.order_by(Task.created_at.desc()).all()
        return [
            {
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "status": t.status,
                "priority": t.priority,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "project_id": t.project_id,
            }
            for t in tasks
        ]
    finally:
        session.close()


def get_task(task_id: str) -> Dict:
    """Gets details of a task by ID."""
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "message": f"Task {task_id} not found."}
        return {
            "status": "success",
            "task": {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "due_date": task.due_date.isoformat() if task.due_date else None,
                "project_id": task.project_id,
            },
        }
    finally:
        session.close()


def update_task(task_id: str, title: Optional[str] = None, status: Optional[str] = None, priority: Optional[str] = None, due_date: Optional[str] = None) -> Dict:
    """Updates an existing task."""
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "message": f"Task {task_id} not found."}
        if title:
            task.title = title
        if status:
            task.status = status
            if status == "completed":
                task.completed_at = datetime.now(timezone.utc)
        if priority:
            task.priority = priority
        if due_date:
            task.due_date = parse_date(due_date)
        
        session.commit()
        session.refresh(task)
        return {
            "status": "success",
            "task": {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "due_date": task.due_date.isoformat() if task.due_date else None,
                "project_id": task.project_id,
            },
        }
    finally:
        session.close()


def complete_task(task_id: str) -> Dict:
    """Marks a task as completed."""
    return update_task(task_id=task_id, status="completed")


def delete_task(task_id: str) -> Dict:
    """Deletes a task by ID."""
    session = SessionLocal()
    try:
        task = session.query(Task).filter(Task.id == task_id).first()
        if task:
            session.delete(task)
            session.commit()
        return {"status": "success", "message": f"Task {task_id} deleted."}
    finally:
        session.close()


def create_recurring_task(title: str, cron_expression: str = "0 9 * * 1", frequency: str = "weekly", interval: str = "1", description: Optional[str] = None) -> Dict:
    """Creates a task with an associated recurrence record."""
    session = SessionLocal()
    try:
        task = Task(
            id=str(uuid.uuid4()),
            title=title,
            description=description,
            status="pending",
            priority="medium",
            is_recurring=True,
        )
        session.add(task)
        session.flush()

        recurrence = TaskRecurrence(
            id=str(uuid.uuid4()),
            task_id=task.id,
            frequency=frequency,
            interval=interval,
        )
        session.add(recurrence)
        session.commit()
        return {
            "status": "success",
            "recurring_task": {
                "id": recurrence.id,
                "task_id": task.id,
                "title": task.title,
                "frequency": recurrence.frequency,
                "cron_expression": cron_expression,
            },
        }
    finally:
        session.close()
