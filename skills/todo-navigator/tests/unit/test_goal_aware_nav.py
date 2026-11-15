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


class PrevReportsGoalsTest(GoalHarness):
    def write_events(self, *lines: str) -> None:
        import os
        from unittest import mock

        from todo_navigator.parser import get_shadow_dir

        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.cache)}):
            store = get_shadow_dir(self.repo)
        store.mkdir(parents=True, exist_ok=True)
        (store / "trajectories.jsonl").write_text("".join(f"{ln}\n" for ln in lines), encoding="utf-8")

    def test_prev_reports_the_last_finished_goal_and_its_successor(self) -> None:
        self.write_events(
            '{"at":"2026-11-01T09:00:00Z","goal":"g-old","branch":"feat/old","event":"goal_closed","closedBy":"check"}',
            '{"at":"2026-11-02T09:00:00Z","goal":"g-feat-export","branch":"feat/export","event":"goal_closed","closedBy":"check"}',
            '{"at":"2026-11-02T09:05:00Z","event":"goal_started","goal":"g-feat-export","branch":"feat/export",'
            '"from":"g-feat-export","previousStatus":"closed"}',
        )
        r = self.todo("prev")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Goal: g-feat-export closed (check)", r.stdout)
        self.assertIn("2026-11-02", r.stdout)
        self.assertNotIn("g-old", r.stdout)
        self.assertIn("next goal drafted", r.stdout)

    def test_prev_without_goal_events_prints_no_goal_line(self) -> None:
        self.assertNotIn("Goal:", self.todo("prev").stdout)


if __name__ == "__main__":
    unittest.main()
