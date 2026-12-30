"""Offline tests for scripts/synth.py: synthetic portfolio and flow graph generation."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pressure
import synth


class SynthMonday(unittest.TestCase):
    def test_monday_returns_start_of_current_week(self):
        m = synth.monday()
        today = dt.date.today()
        self.assertIsInstance(m, dt.date)
        self.assertEqual(m.weekday(), 0)
        self.assertLessEqual(m, today)
        self.assertGreater(m, today - dt.timedelta(days=7))


class SynthBuild(unittest.TestCase):
    def setUp(self):
        self.issues = synth.build()

    def test_uses_generic_placeholder_base_and_project(self):
        self.assertEqual(synth.P, "PLT")
        self.assertIn("example.invalid", synth.BASE)
        for k, v in self.issues.items():
            self.assertEqual(v["url"], f"{synth.BASE}/browse/{k}")

    def test_contains_core_epics_and_external_neighbours(self):
        core = {k for k, v in self.issues.items() if v["core"]}
        non_core = {k for k, v in self.issues.items() if not v["core"]}
        self.assertEqual(core, {f"PLT-{n}" for n in range(10, 21)})
        self.assertTrue({"SEC-3", "NET-7", "APP-5", "APP-8", "APP-9", "OPS-4", "PLT-90", "PLT-91"}.issubset(non_core))

    def test_blocks_and_blocked_by_links_are_symmetric(self):
        for k, v in self.issues.items():
            for ref in v["blocks"]:
                target = self.issues[ref["k"]]
                self.assertIn(k, [r["k"] for r in target["blockedBy"]])
                self.assertEqual(ref["ext"], ref["k"].split("-")[0] != synth.P)
            for ref in v["blockedBy"]:
                source = self.issues[ref["k"]]
                self.assertIn(k, [r["k"] for r in source["blocks"]])
                self.assertEqual(ref["ext"], ref["k"].split("-")[0] != synth.P)

    def test_finalize_flags_and_warnings_populated(self):
        # PLT-10 is blocked by SEC-3 (external, Backlog) and blocks APP-5 (external)
        p10 = self.issues["PLT-10"]
        self.assertTrue(p10["ext_in"])
        self.assertTrue(p10["ext_out"])
        self.assertFalse(p10["ext"])
        self.assertTrue(any("SEC-3" in w for w in p10["warn"]))
        self.assertTrue(self.issues["SEC-3"]["ext"])

    def test_deliberately_mixed_portfolio_cases_exist(self):
        epics = {k: v for k, v in self.issues.items() if v["core"]}
        self.assertTrue(any(not v["who"] for v in epics.values()), "expected unowned epic")
        self.assertTrue(any(v["children"] == 0 for v in epics.values()), "expected unsliced epic")
        self.assertTrue(any(v["flagged"] for v in epics.values()), "expected flagged impediment")
        self.assertTrue(any(v["start"] is None and v["end"] is None for v in epics.values()), "expected undated epic")
        self.assertTrue(any(not v["par"] for v in epics.values()), "expected orphan epic")
        self.assertTrue(any(v["due"] and v["refine"] == "Ready" for v in epics.values()), "expected committed epic")


class SynthFlow(unittest.TestCase):
    def setUp(self):
        self.nodes = synth.flow()

    def test_flow_contains_stories_and_expected_fields(self):
        required = {"key", "sum", "st", "type", "who", "due", "age", "team", "blocks", "ext"}
        for k, v in self.nodes.items():
            self.assertTrue(required.issubset(v.keys()), k)
            self.assertEqual(v["key"], k)
        for sk in ("PLT-31", "PLT-32", "PLT-33", "PLT-34", "PLT-35"):
            self.assertIn(sk, self.nodes)
            self.assertEqual(self.nodes[sk]["type"], "Story")
        self.assertEqual(set(self.nodes["PLT-31"]["blocks"]), {"PLT-10", "PLT-90"})
        self.assertEqual(self.nodes["PLT-90"]["who"], "Ana")
        self.assertIsNotNone(self.nodes["PLT-91"]["due"])
        self.assertIsNotNone(self.nodes["NET-7"]["due"])

    def test_flow_feeds_pressure_render_cleanly(self):
        html_out, md_out, flagged = pressure.render(self.nodes, synth.P, synth.BASE, synth.NAMES)
        self.assertGreater(flagged, 0)
        self.assertIn("What blocks the most", html_out)
        self.assertIn("# Chase list", md_out)


if __name__ == "__main__":
    unittest.main()
