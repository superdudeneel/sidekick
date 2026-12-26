import unittest
from unittest.mock import patch

from coding_agent_harness import todos

class TodoTests(unittest.TestCase):

    def setUp(self):
        state = patch.object(todos, "TODOS", [])
        state.start()
        self.addCleanup(state.stop)

    def test_single_active_task(self):
        tasks = [
            {
                "content": "Read file",
                "activeForm": "Reading File",
                "status": "in_progress",
            }
        ]

        todos.write_todos(tasks)

        self.assertEqual(todos.active_form(), "Reading File")

    def test_multiple_active_tasks_rejected(self):
        tasks = [
            {
                "content": "Read",
                "activeForm": "Reading",
                "status": "in_progress",
            },
            {
                "content": "Edit",
                "activeForm": "Editing",
                "status": "in_progress",
            },
        ]

        result = todos.write_todos(tasks)

        self.assertIn("Error", result)
        self.assertEqual(todos.TODOS, [])

    def test_clear_todos(self):
        todos.write_todos([
            {
                "content": "Read",
                "activeForm": "Reading",
                "status": "done"
            }
        ])

        todos.write_todos([])

        self.assertEqual(todos.TODOS, [])

    def test_default_active_form(self):
        self.assertEqual(todos.active_form(), "thinking")


if __name__ == "__main__":
    unittest.main()
