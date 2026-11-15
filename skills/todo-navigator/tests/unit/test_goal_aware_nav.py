"""`todo next` and `todo prev` follow the current branch's goal, run as a subprocess against a temp repo."""

from __future__ import annotations

import unittest

from tests.unit.test_add_metadata import GoalHarness

BACKLOG = (
    "# Backlog\n\n## NOW\n"
    "- [ ] Unrelated urgent <!-- [id: other] [prio: P0] [wsjf: 9/1] -->\n"
    "- [ ] Write CSV writer <!-- [id: csv-writer] [prio: P1] [wsjf: 3/1] [goal: g-feat-export] -->\n"
    "- [ ] Wire export command "
    "<!-- [id: csv-cmd] [prio: P1] [wsjf: 2/1] [goal: g-feat-export] [depends: csv-writer] -->\n"
)


class NextFollowsGoalTest(GoalHarness):
    def setUp(self) -> None:
        super().setUp()
        (self.repo / "TODO.md").write_text(BACKLOG, encoding="utf-8")

    def test_with_an_active_goal_next_picks_the_goals_ready_task_over_a_higher_wsjf_unlinked_one(self) -> None:
        self.write_goal("active")
        r = self.todo("next")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("csv-writer", r.stdout)
        self.assertNotIn("Unrelated urgent", r.stdout)
        self.assertIn("g-feat-export", r.stdout)

    def test_next_all_ignores_the_goal_and_takes_the_whole_backlog(self) -> None:
        self.write_goal("active")
        r = self.todo("next", "--all")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Unrelated urgent", r.stdout)

    def test_a_draft_goal_does_not_scope_next(self) -> None:
        self.write_goal("draft")
        self.assertIn("Unrelated urgent", self.todo("next").stdout)

    def test_an_active_goal_with_no_ready_tasks_says_so_and_points_at_goal_instead_of_wandering(self) -> None:
        self.write_goal("active")
        (self.repo / "TODO.md").write_text(
            "# Backlog\n\n## NOW\n"
            "- [ ] Unrelated urgent <!-- [id: other] [prio: P0] [wsjf: 9/1] -->\n"
            "- [x] Write CSV writer <!-- [id: csv-writer] [prio: P1] [goal: g-feat-export] -->\n",
            encoding="utf-8",
        )
        r = self.todo("next")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("g-feat-export", r.stdout)
        self.assertIn("/goal", r.stdout)
        self.assertNotIn("Next Actionable Task", r.stdout)


if __name__ == "__main__":
    unittest.main()
