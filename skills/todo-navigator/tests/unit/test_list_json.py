"""`todo list --json`: every open card with its goal link and claimant."""

from __future__ import annotations

import json
import unittest

from tests.unit.test_add_metadata import CliHarness

BACKLOG = """# Backlog

- [ ] Linked <!-- [id: linked] [prio: P1] [goal: g-x] -->
- [ ] Unlinked <!-- [id: unlinked] [prio: P2] -->
- [ ] Claimed <!-- [id: claimed] [prio: P2] [wip: agent-a] [since: 2026-11-01T10:00Z] -->
- [ ] Blocked <!-- [id: blocked] [prio: P2] [depends: linked] -->
- [x] Finished <!-- [id: finished] [prio: P2] [goal: g-x] -->
"""


def card(task_id: str, title: str, goal: str = "", claimed_by: str = "") -> dict:
    return {"id": task_id, "title": title, "goal": goal, "claimed_by": claimed_by}


class ListJsonTest(CliHarness):
    def setUp(self) -> None:
        super().setUp()
        (self.repo / "TODO.md").write_text(BACKLOG, encoding="utf-8")

    def list_json(self, *args: str) -> list:
        r = self.todo("list", "--json", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_stdout_is_one_json_array_of_all_open_cards(self) -> None:
        self.assertEqual(
            self.list_json(),
            [
                card("linked", "Linked", goal="g-x"),
                card("unlinked", "Unlinked"),
                card("claimed", "Claimed", claimed_by="agent-a"),
                card("blocked", "Blocked"),
            ],
        )

    def test_query_filters_the_json(self) -> None:
        self.assertEqual(self.list_json("unlink"), [card("unlinked", "Unlinked")])

    def test_query_without_a_match_prints_an_empty_array_and_exits_1(self) -> None:
        r = self.todo("list", "--json", "nothing-like-this")
        self.assertEqual((r.returncode, json.loads(r.stdout)), (1, []))

    def test_empty_backlog_prints_an_empty_array(self) -> None:
        (self.repo / "TODO.md").write_text("# Backlog\n", encoding="utf-8")
        self.assertEqual(self.list_json(), [])

    def test_missing_todo_md_prints_an_empty_array(self) -> None:
        (self.repo / "TODO.md").unlink()
        self.assertEqual(self.list_json(), [])


if __name__ == "__main__":
    unittest.main()
