"""Offline tests for scripts/pressure.py: flow graph loading, analysis, WIP, external holds, and HTML/Markdown rendering."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pressure


def node(key, *, st="Backlog", typ="Story", who="Alice", due=None, age=5, team="Team A", blocks=None, ext=False, summary=None):
    return dict(
        key=key,
        sum=summary or f"Summary for {key}",
        st=st,
        type=typ,
        who=who,
        due=due,
        age=age,
        team=team,
        blocks=list(blocks or []),
        ext=ext,
    )


class Analyse(unittest.TestCase):
    TODAY = dt.date(2026, 6, 15)

    def test_transitive_downstream_epics_consumers_and_earliest_need(self):
        nodes = {
            "PROJ-1": node("PROJ-1", st="Backlog", who="", age=20, blocks=["PROJ-2"]),
            "PROJ-2": node("PROJ-2", st="In Progress", typ="Epic", due="2026-07-10", age=25, blocks=["PROJ-3", "EXT-1"]),
            "PROJ-3": node("PROJ-3", st="Funnel", typ="Epic", due="2026-07-01"),
            "EXT-1": node("EXT-1", st="Backlog", typ="Story", who="", due="2026-06-20", ext=True, team=""),
        }
        top = pressure.analyse(nodes, "PROJ", today=self.TODAY)
        self.assertEqual(top, ["PROJ-1", "PROJ-2"])
        self.assertEqual(nodes["PROJ-1"]["down"], 3)
        self.assertEqual(nodes["PROJ-1"]["down_epics"], 2)
        self.assertEqual(nodes["PROJ-1"]["consumers"], ["EXT"])
        self.assertEqual(nodes["PROJ-1"]["next_need"], "2026-06-20")
        self.assertIn("no owner", nodes["PROJ-1"]["flags"])
        self.assertIn("idle 20d, not started", nodes["PROJ-1"]["flags"])
        self.assertIn("stalled 25d", nodes["PROJ-2"]["flags"])

    def test_overdue_due_soon_and_external_no_owner_suppressed(self):
        nodes = {
            "PROJ-1": node("PROJ-1", st="In Progress", who="Bob", due="2026-06-10", age=3, blocks=["PROJ-2", "PROJ-3"]),
            "PROJ-2": node("PROJ-2", st="Backlog", who="Bob", due="2026-06-25", age=2, blocks=["PROJ-3", "PROJ-4"]),
            "PROJ-3": node("PROJ-3", st="Backlog", who="Bob", age=1),
            "PROJ-4": node("PROJ-4", st="Backlog", who="Bob", age=1),
            "EXT-9": node("EXT-9", st="Backlog", who="", due=None, age=30, ext=True, team="", blocks=["PROJ-1"]),
        }
        top = pressure.analyse(nodes, "PROJ", today=self.TODAY)
        self.assertIn("overdue 5d", nodes["PROJ-1"]["flags"])
        self.assertIn("due in 10d", nodes["PROJ-2"]["flags"])
        self.assertNotIn("no owner", nodes["EXT-9"]["flags"])
        self.assertIn("idle 30d, not started", nodes["EXT-9"]["flags"])
        self.assertEqual(top[0], "EXT-9")

    def test_cycle_does_not_infinite_loop(self):
        nodes = {
            "PROJ-1": node("PROJ-1", blocks=["PROJ-2"]),
            "PROJ-2": node("PROJ-2", blocks=["PROJ-3"]),
            "PROJ-3": node("PROJ-3", blocks=["PROJ-1"]),
        }
        top = pressure.analyse(nodes, "PROJ", today=self.TODAY)
        self.assertEqual(sorted(top), ["PROJ-1", "PROJ-2", "PROJ-3"])
        for k in top:
            self.assertEqual(nodes[k]["down"], 2)


class WipAndExternals(unittest.TestCase):
    def test_wip_counts_inflight_epics_work_and_queue_excluding_externals(self):
        nodes = {
            "PROJ-1": node("PROJ-1", st="Implementing", typ="Epic", team="Alpha"),
            "PROJ-2": node("PROJ-2", st="In Progress", typ="Story", team="Alpha"),
            "PROJ-3": node("PROJ-3", st="Backlog", typ="Story", team="Alpha"),
            "PROJ-4": node("PROJ-4", st="Analyzing", typ="Task", team=""),
            "EXT-1": node("EXT-1", st="In Progress", typ="Epic", team="Other", ext=True),
        }
        w = pressure.wip(nodes, "PROJ")
        self.assertEqual(w["Alpha"], {"inflight": 2, "epic": 1, "work": 1, "queue": 1})
        self.assertEqual(w["(no team)"], {"inflight": 1, "work": 1})
        self.assertNotIn("Other", w)

    def test_externals_holding_groups_by_external_project(self):
        nodes = {
            "PROJ-1": node("PROJ-1"),
            "PROJ-2": node("PROJ-2"),
            "SEC-1": node("SEC-1", ext=True, team="", blocks=["PROJ-1", "PROJ-2"]),
            "NET-2": node("NET-2", ext=True, team="", blocks=["PROJ-1"]),
            "OPS-3": node("OPS-3", ext=True, team="", blocks=["SEC-1"]),  # only blocks another external
        }
        held = pressure.externals_holding(nodes, "PROJ")
        self.assertEqual(held, {"SEC": [("SEC-1", ["PROJ-1", "PROJ-2"])], "NET": [("NET-2", ["PROJ-1"])]})


class FromJira(unittest.TestCase):
    def test_from_jira_builds_graph_and_hydrates_externals_offline(self):
        today_str = dt.date.today().isoformat() + "T00:00:00.000+0000"

        def fake_get(path, **q):
            if path == "/rest/api/3/field":
                return [{"name": "Team", "id": "customfield_100"}]
            if path == "/rest/api/3/search/jql" and "project = PROJ" in q["jql"]:
                return {
                    "issues": [
                        {
                            "key": "PROJ-1",
                            "fields": {
                                "summary": "Internal task",
                                "status": {"name": "In Progress"},
                                "assignee": {"displayName": "Ana"},
                                "issuetype": {"name": "Story"},
                                "statuscategorychangedate": today_str,
                                "duedate": "2026-08-01",
                                "customfield_100": {"name": "Team A"},
                                "issuelinks": [
                                    {
                                        "type": {"name": "Blocks"},
                                        "outwardIssue": {
                                            "key": "PROJ-2",
                                            "fields": {"summary": "Blocked epic", "status": {"name": "Backlog"}},
                                        },
                                    },
                                    {
                                        "type": {"name": "Blocks"},
                                        "inwardIssue": {
                                            "key": "EXT-5",
                                            "fields": {"summary": "External dep", "status": {"name": "To Do"}},
                                        },
                                    },
                                    {
                                        "type": {"name": "Blocks"},
                                        "outwardIssue": {
                                            "key": "PROJ-99",
                                            "fields": {"summary": "Already done", "status": {"name": "Done"}},
                                        },
                                    },
                                    {
                                        "type": {"name": "Relates"},
                                        "outwardIssue": {
                                            "key": "PROJ-88",
                                            "fields": {"summary": "Ignored relation", "status": {"name": "Backlog"}},
                                        },
                                    },
                                ],
                            },
                        },
                        {
                            "key": "PROJ-2",
                            "fields": {
                                "summary": "Blocked epic",
                                "status": {"name": "Backlog"},
                                "assignee": None,
                                "issuetype": {"name": "Epic"},
                                "statuscategorychangedate": today_str,
                                "duedate": None,
                                "customfield_100": {"name": "Team A"},
                                "issuelinks": [],
                            },
                        },
                    ]
                }
            if path == "/rest/api/3/search/jql" and "EXT-5" in q["jql"]:
                return {
                    "issues": [
                        {
                            "key": "EXT-5",
                            "fields": {
                                "assignee": {"displayName": "Ext Owner"},
                                "duedate": "2026-07-15",
                                "statuscategorychangedate": today_str,
                                "issuetype": {"name": "Task"},
                            },
                        }
                    ]
                }
            raise AssertionError(f"Unexpected call: {path} {q}")

        nodes = pressure.from_jira(fake_get, "https://jira.example.com", "PROJ")
        self.assertEqual(set(nodes), {"PROJ-1", "PROJ-2", "EXT-5"})
        self.assertEqual(nodes["PROJ-1"]["blocks"], ["PROJ-2"])
        self.assertEqual(nodes["PROJ-1"]["team"], "Team A")
        self.assertEqual(nodes["EXT-5"]["blocks"], ["PROJ-1"])
        self.assertTrue(nodes["EXT-5"]["ext"])
        self.assertEqual(nodes["EXT-5"]["who"], "Ext Owner")
        self.assertEqual(nodes["EXT-5"]["type"], "Task")
        self.assertEqual(nodes["EXT-5"]["due"], "2026-07-15")


class Render(unittest.TestCase):
    def test_render_escapes_html_groups_chase_list_and_lists_externals(self):
        nodes = {
            "PROJ-1": node("PROJ-1", st="Backlog", who="", age=20, summary="Fix <script>&x", blocks=["PROJ-2", "PROJ-3"]),
            "PROJ-2": node("PROJ-2", st="In Progress", who="Bob", age=30, blocks=["PROJ-3", "PROJ-4"]),
            "PROJ-3": node("PROJ-3", st="Backlog", who="Bob", age=2),
            "PROJ-4": node("PROJ-4", st="Backlog", who="Bob", age=2),
            "SEC-7": node("SEC-7", st="Backlog", who="Sec Lead", due="2026-09-01", ext=True, team="", blocks=["PROJ-1"]),
        }
        html_out, md_out, flagged = pressure.render(nodes, "PROJ", "https://jira.example.com", {"SEC": "Security"})
        self.assertGreaterEqual(flagged, 2)
        self.assertIn("Fix &lt;script&gt;&amp;x", html_out)
        self.assertNotIn("<script>&x", html_out)
        self.assertIn("https://jira.example.com/browse/PROJ-1", html_out)
        self.assertIn("## Unowned", md_out)
        self.assertIn("## Bob", md_out)
        self.assertIn("### Security", md_out)
        self.assertLess(md_out.index("## Unowned"), md_out.index("## Bob"))

    def test_render_empty_shows_nothing_flagged(self):
        html_out, md_out, flagged = pressure.render({}, "PROJ", "https://jira.example.com", {})
        self.assertEqual(flagged, 0)
        self.assertIn("Nothing flagged.", html_out)
        self.assertIn("# Chase list", md_out)

    def test_assets_are_embed_safe(self):
        self.assertNotIn("</script", pressure.JS.lower())
        self.assertIn("wiptab", pressure.JS)
        self.assertIn(".pr", pressure.CSS)


if __name__ == "__main__":
    unittest.main()
