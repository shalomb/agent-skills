"""Offline tests for scripts/jira_dag.py: Mermaid DAG generation, critical path styling, report output, and CLI."""
import argparse
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import jira_dag
from jira_common import finalize


def fake_mmdc_ok(cmd, **kwargs):
    out_path = cmd[cmd.index("-o") + 1]
    with open(out_path, "w") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg"><g id="dag"/></svg>')
    return subprocess.CompletedProcess(cmd, 0, "", "")


def sample_issues():
    base = "https://jira.example.com"
    I = {
        "PROJ-1": dict(key="PROJ-1", sum="Core setup", st="Implementing", pr="High", ws=12.0, who="Ana", team="A",
                       par="INIT-1", pardue=None, parsum="Init", start="2026-01-01", end="2026-02-01",
                       url=f"{base}/browse/PROJ-1", core=True, blocks=[], blockedBy=[], relates=[],
                       children=2, due=None, refine="Ready", flagged=False, labels=[], components=[], tl=[]),
        "PROJ-2": dict(key="PROJ-2", sum="Downstream epic", st="Backlog", pr="Medium", ws=6.0, who="Ben", team="A",
                       par="INIT-1", pardue=None, parsum="Init", start="2026-02-01", end="2026-03-01",
                       url=f"{base}/browse/PROJ-2", core=True, blocks=[], blockedBy=[], relates=[],
                       children=1, due=None, refine="Refine", flagged=False, labels=[], components=[], tl=[]),
        "PROJ-3": dict(key="PROJ-3", sum="Isolated epic", st="Funnel", pr="Low", ws=2.0, who="", team="A",
                       par="", pardue=None, parsum="", start=None, end=None,
                       url=f"{base}/browse/PROJ-3", core=True, blocks=[], blockedBy=[], relates=[],
                       children=0, due=None, refine="", flagged=False, labels=[], components=[], tl=[]),
        "EXT-1": dict(key="EXT-1", sum="External prerequisite", st="Backlog", pr="", ws=None, who="", team="",
                      par="", pardue=None, parsum="", start=None, end=None,
                      url=f"{base}/browse/EXT-1", core=False, blocks=[], blockedBy=[], relates=[],
                      children=None, due=None, refine="", flagged=False, labels=[], components=[], tl=[]),
        "APP-2": dict(key="APP-2", sum="External consumer", st="Funnel", pr="", ws=None, who="", team="",
                      par="", pardue=None, parsum="", start=None, end=None,
                      url=f"{base}/browse/APP-2", core=False, blocks=[], blockedBy=[], relates=[],
                      children=None, due=None, refine="", flagged=False, labels=[], components=[], tl=[]),
    }

    def link(a, b):
        I[a]["blocks"].append(dict(k=b, st=I[b]["st"], s=I[b]["sum"], ext=b.split("-")[0] != "PROJ"))
        I[b]["blockedBy"].append(dict(k=a, st=I[a]["st"], s=I[a]["sum"], ext=a.split("-")[0] != "PROJ"))

    link("EXT-1", "PROJ-1")
    link("PROJ-1", "PROJ-2")
    link("PROJ-2", "APP-2")
    I["PROJ-1"]["relates"].append(dict(k="PROJ-3", st="Funnel", s="Isolated epic", ext=False))
    return finalize(I, "PROJ")


class BuildDag(unittest.TestCase):
    def test_build_generates_mermaid_critical_path_and_external_styles(self):
        I = sample_issues()
        args = argparse.Namespace(project="PROJ", relates=False, all=False)
        with mock.patch.object(jira_dag.subprocess, "run", side_effect=fake_mmdc_ok):
            res = jira_dag.build(I, args)

        mmd = res["mmd"]
        self.assertTrue(mmd.startswith("flowchart LR\n"))
        self.assertEqual(res["path"], ["EXT-1", "PROJ-1", "PROJ-2", "APP-2"])
        self.assertEqual(res["isolated"], ["PROJ-3"])
        self.assertNotIn("PROJ-3", res["show"])
        # Critical path arrows use ==> and nodes get star + crit class
        self.assertIn("EXT_1 ==> PROJ_1", mmd)
        self.assertIn("PROJ_1 ==> PROJ_2", mmd)
        self.assertIn("★ PROJ-1", mmd)
        self.assertIn("◀ EXTERNAL IN", mmd)
        self.assertIn("EXTERNAL OUT ▶", mmd)
        self.assertIn("class PROJ_1 extring", mmd)
        self.assertIn("class EXT_1 extnode", mmd)
        self.assertIn("stroke:#d6336c,stroke-width:4.5px", mmd)
        self.assertIn('click PROJ_1 href "https://jira.example.com/browse/PROJ-1" _blank', mmd)
        self.assertIn("<svg", res["svg"])

    def test_build_all_and_relates_include_isolated_and_dotted_edges(self):
        I = sample_issues()
        args = argparse.Namespace(project="PROJ", relates=True, all=True)
        with mock.patch.object(jira_dag.subprocess, "run", side_effect=fake_mmdc_ok):
            res = jira_dag.build(I, args)

        self.assertIn("PROJ-3", res["show"])
        self.assertIn("PROJ_1 -.- PROJ_3", res["mmd"])
        self.assertIn("stroke:#cbd5e1,stroke-width:1.4px", res["mmd"])

    def test_build_exits_cleanly_when_mmdc_fails(self):
        I = sample_issues()
        args = argparse.Namespace(project="PROJ", relates=False, all=False)
        fail = subprocess.CompletedProcess(["mmdc"], 1, "", "boom")
        with mock.patch.object(jira_dag.subprocess, "run", return_value=fail):
            with self.assertRaises(SystemExit) as cm:
                jira_dag.build(I, args)
        self.assertIn("mmdc failed: boom", str(cm.exception))


class ReportAndMain(unittest.TestCase):
    def test_report_prints_summary_critical_path_and_hidden_isolated(self):
        I = sample_issues()
        args = argparse.Namespace(project="PROJ", relates=False, all=False)
        with mock.patch.object(jira_dag.subprocess, "run", side_effect=fake_mmdc_ok):
            res = jira_dag.build(I, args)
        buf = io.StringIO()
        with redirect_stdout(buf):
            jira_dag.report(I, res, args)
        out = buf.getvalue()
        self.assertIn("nodes=4 blocks_edges=3 critical_path_len=3 external_ring=2", out)
        self.assertIn("critical path: EXT-1 -> PROJ-1 -> PROJ-2 -> APP-2", out)
        self.assertIn("external: PROJ-1 in", out)
        self.assertIn("1 epics with no links hidden (use --all): 3", out)

    def test_main_writes_mmd_svg_and_html(self):
        I = sample_issues()
        with tempfile.TemporaryDirectory() as td:
            out_mmd = os.path.join(td, "proj.mmd")
            argv = ["jira_dag.py", "--url", "https://jira.example.com", "--project", "PROJ", "--out", out_mmd]
            buf = io.StringIO()
            with mock.patch.object(sys, "argv", argv), \
                 mock.patch.object(jira_dag, "client", return_value=lambda *a, **k: {}), \
                 mock.patch.object(jira_dag, "collect", return_value=I), \
                 mock.patch.object(jira_dag.subprocess, "run", side_effect=fake_mmdc_ok), \
                 redirect_stdout(buf):
                jira_dag.main()
            for ext in (".mmd", ".svg", ".html"):
                path = os.path.join(td, "proj" + ext)
                self.assertTrue(os.path.isfile(path), path)
                self.assertGreater(os.path.getsize(path), 0, path)
            self.assertIn("PROJ · epic dependencies", open(os.path.join(td, "proj.html")).read())

    def test_main_handles_empty_collect_result(self):
        with tempfile.TemporaryDirectory() as td:
            out_mmd = os.path.join(td, "empty.mmd")
            argv = ["jira_dag.py", "--url", "https://jira.example.com", "--project", "PROJ", "--out", out_mmd]
            buf = io.StringIO()
            with mock.patch.object(sys, "argv", argv), \
                 mock.patch.object(jira_dag, "client", return_value=lambda *a, **k: {}), \
                 mock.patch.object(jira_dag, "collect", return_value={}), \
                 redirect_stdout(buf):
                jira_dag.main()
            self.assertIn("no issues match", open(out_mmd).read())
            self.assertIn("nodes=0", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
