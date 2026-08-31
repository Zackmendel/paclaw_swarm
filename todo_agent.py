"""Task Specialist Agent connected with persistent task database tools (Phase 2)."""

from google.adk.agents import Agent
from pa_agent.task_tools import (
    complete_task,
    create_recurring_task,
    create_task,
    delete_task,
    get_task,
    list_tasks,
    update_task,
)

todo_agent = Agent(
    name="todo_agent",
    model="gemini-2.5-flash",
    description="Manages tasks, to-dos, priorities, due dates, recurring tasks, and task lists.",
    instruction="""You are a persistent task management specialist.
You help users manage tasks and to-do items using your available database tools.
Always call the appropriate tool when asked to create, list, view, update, complete, delete, or schedule tasks.""",
    tools=[
        create_task,
        list_tasks,
        get_task,
        update_task,
        complete_task,
        delete_task,
        create_recurring_task,
    ],
)
