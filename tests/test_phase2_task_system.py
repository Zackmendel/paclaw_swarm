"""Unit tests for Phase 2 Persistent Task System using SQLAlchemy & Supabase."""

import unittest
from pa_agent.task_tools import (
    complete_task,
    create_recurring_task,
    create_task,
    delete_task,
    get_task,
    list_tasks,
    update_task,
)


class TestPhase2PersistentTaskSystem(unittest.TestCase):

    def test_task_lifecycle(self):
        # 1. Create task
        res_create = create_task(title="Review project proposal", priority="high", due_date="2026-09-01T09:00:00Z")
        self.assertEqual(res_create["status"], "success")
        task_id = res_create["task"]["id"]

        # 2. Get task
        res_get = get_task(task_id)
        self.assertEqual(res_get["status"], "success")
        self.assertEqual(res_get["task"]["title"], "Review project proposal")

        # 3. List tasks
        all_tasks = list_tasks()
        self.assertTrue(any(t["id"] == task_id for t in all_tasks))

        # 4. Update task / move to tomorrow
        res_update = update_task(task_id=task_id, due_date="2026-09-02T09:00:00Z")
        self.assertEqual(res_update["status"], "success")

        # 5. Complete task
        res_complete = complete_task(task_id)
        self.assertEqual(res_complete["status"], "success")

        # 6. Delete task
        res_delete = delete_task(task_id)
        self.assertEqual(res_delete["status"], "success")

    def test_recurring_task(self):
        res_rec = create_recurring_task(title="Weekly planning", cron_expression="0 9 * * 1")
        self.assertEqual(res_rec["status"], "success")
        self.assertEqual(res_rec["recurring_task"]["title"], "Weekly planning")

        # Cleanup recurring task
        delete_task(res_rec["recurring_task"]["task_id"])


if __name__ == "__main__":
    unittest.main()
