"""Unit tests for worktree tag parsing and round-trip."""

from __future__ import annotations

import unittest

from todo_navigator.models import Task
from todo_navigator.parser import parse_todo_line


class TestWorktreeTag(unittest.TestCase):
    def test_task_with_worktree_round_trips(self) -> None:
        """A Task with worktree field renders the tag and parses it back."""
        task = Task(
            id="feature-work",
            title="Implement feature X",
            worktree="feat/branch-name",
        )
        line = task.to_markdown_line()
        self.assertIn("[worktree: feat/branch-name]", line)

        parsed = parse_todo_line(line)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.worktree, "feat/branch-name")

    def test_task_without_worktree_tag_preserves_behavior(self) -> None:
        """A task without worktree tag parses with empty worktree and renders without tag."""
        line = "- [ ] Regular task <!-- [id: regular-task] [prio: P1] -->"

        parsed = parse_todo_line(line)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.worktree, "")

        # When rendered back, no worktree tag should appear
        rendered = parsed.to_markdown_line()
        self.assertNotIn("[worktree:", rendered)


if __name__ == "__main__":
    unittest.main()
