"""Cards from the artefacts under the agent-skills shadow root, plus user edits."""
import json
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from hub import cards, store  # noqa: E402


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class CardsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "agent-skills"
        self.fs = pathlib.Path(self.tmp.name) / "fs"

    def tearDown(self):
        self.tmp.cleanup()

    def by_source(self, source):
        return [c for c in cards.collect(self.root) if c["source"] == source]

    def test_understand_runs_become_cards_with_report_links(self):
        write(self.root / "understand" / "catalog.json", json.dumps([{
            "repo_slug": "home-unop-proj", "lens": "full", "target": None,
            "run_id": "20261102T184155Z", "timestamp": "2026-11-02T18:41:55+00:00",
            "summary": "Full overview of 15 files.",
            "report_rel_url": "home-unop-proj/full/20261102T184155Z/report.html"}]))
        [c] = self.by_source("understand")
        self.assertEqual(c["url"], "/r/understand/home-unop-proj/full/20261102T184155Z/report.html")
        self.assertEqual(c["summary"], "Full overview of 15 files.")
        self.assertEqual(c["date"], "2026-11-02")
        self.assertEqual(c["kv"]["lens"], "full")

    def test_docs_library_entries_become_cards(self):
        write(self.root / "docs" / "index.json", json.dumps([{
            "title": "Connecting teams", "kind": "brief", "date": "2026-11-14",
            "summary": "Agree one intake.", "tags": ["takos"], "repo": "org/infra",
            "origin": "/home/u/infra/.worktrees/rr/docs/six.md",
            "path": "brief/2026-11-14-connecting-teams/index.html"}]))
        [c] = self.by_source("doc")
        self.assertEqual(c["title"], "Connecting teams")
        self.assertEqual(c["url"], "/r/docs/brief/2026-11-14-connecting-teams/index.html")
        self.assertEqual(c["tags"], ["takos"])
        self.assertEqual(c["repo"], "infra")
        self.assertEqual(c["worktree"], "rr")
        self.assertEqual(c["kv"]["kind"], "brief")

    def test_handoffs_use_their_directory_for_repo_and_worktree(self):
        write(self.root / "handoffs" / "x" / "20261105-055718-ab.md",
              "---\ntype: handoff\ncreated: 2026-11-05T04:57:18Z\n"
              "directory: /home/u/repo/.worktrees/feat-ui\n---\n\n# Hand-off: ui gate\n\nNext: wire the gate.\n")
        [c] = self.by_source("handoff")
        self.assertEqual(c["title"], "Hand-off: ui gate")
        self.assertEqual((c["repo"], c["worktree"]), ("repo", "feat-ui"))
        self.assertEqual(c["date"], "2026-11-05")
        self.assertTrue(c["url"].endswith("20261105-055718-ab.md"))

    def test_published_folders_and_teach_topics_become_cards(self):
        write(self.root / "po" / "pi-plan" / "index.html", "<title>TAKOSDSO · portfolio</title>")
        write(self.root / "teach" / "aws-sso" / "mission.md", "# Mission: Operating aws-sso\n\n## Why\nLogins break.\n")
        [po] = self.by_source("published")
        self.assertEqual((po["title"], po["url"]), ("TAKOSDSO · portfolio", "/r/po/pi-plan/"))
        [teach] = self.by_source("teach")
        self.assertEqual(teach["title"], "Mission: Operating aws-sso")
        self.assertEqual(teach["url"], "/r/teach/aws-sso/")

    def test_a_broken_source_is_skipped_not_fatal(self):
        write(self.root / "understand" / "catalog.json", "{broken")
        write(self.root / "po" / "a" / "index.html", "<title>A</title>")
        self.assertEqual([c["source"] for c in cards.collect(self.root)], ["published"])

    def test_summaries_drop_markdown_marks_and_list_numbers(self):
        md = "# T\n\n1. Refresh with `~/.cache/x.sh` and **then** see [docs](http://a).\n"
        self.assertEqual(cards.first_paragraph(md), "Refresh with ~/.cache/x.sh and then see docs.")

    def test_one_unreadable_file_does_not_hide_its_neighbours(self):
        write(self.root / "po" / "a" / "index.html", "<title>A</title>")
        write(self.root / "po" / "b" / "index.html", "<title>B</title>")
        os.chmod(self.root / "po" / "a" / "index.html", 0)
        try:
            self.assertEqual([c["title"] for c in self.by_source("published")], ["B"])
        finally:
            os.chmod(self.root / "po" / "a" / "index.html", 0o644)

    def test_card_ids_are_stable_across_runs(self):
        write(self.root / "po" / "a" / "index.html", "<title>A</title>")
        self.assertEqual(cards.collect(self.root)[0]["id"], cards.collect(self.root)[0]["id"])

    def test_repo_from_a_slug_resolves_against_real_directories(self):
        write(self.fs / "home" / "u" / "one-two" / ".worktrees" / "feat-x" / "f", "")
        slug = str(self.fs / "home" / "u" / "one-two" / ".worktrees" / "feat-x").strip("/").replace("/", "-")
        self.assertEqual(cards.place_from_slug(slug), ("one-two", "feat-x"))


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name) / "overlay.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_edits_replace_tags_and_merge_kv_onto_cards(self):
        s = store.Overlay(self.path)
        s.edit("c1", {"tags": ["takos", "triage"], "kv": {"pi": "3-26"}})
        [card] = s.apply([{"id": "c1", "tags": ["old"], "kv": {"kind": "brief"}}])
        self.assertEqual(card["tags"], ["takos", "triage"])
        self.assertEqual(card["kv"], {"kind": "brief", "pi": "3-26"})

    def test_edits_survive_a_reload(self):
        store.Overlay(self.path).edit("c1", {"tags": ["a"]})
        self.assertEqual(store.Overlay(self.path).apply([{"id": "c1", "tags": [], "kv": {}}])[0]["tags"], ["a"])

    def test_an_empty_kv_value_removes_the_key(self):
        s = store.Overlay(self.path)
        s.edit("c1", {"kv": {"kind": ""}})
        self.assertEqual(s.apply([{"id": "c1", "tags": [], "kv": {"kind": "brief"}}])[0]["kv"], {})

    def test_bad_edits_are_refused(self):
        s = store.Overlay(self.path)
        for bad in ({"tags": "x"}, {"tags": ["a b"]}, {"kv": {"k": 3}}, {"title": "x"}):
            with self.assertRaises(ValueError):
                s.edit("c1", bad)

    def test_vocabulary_counts_tags_keys_and_values(self):
        vocab = store.vocabulary([{"tags": ["a", "b"], "kv": {"pi": "3-26"}},
                                  {"tags": ["a"], "kv": {"pi": "4-26"}}])
        self.assertEqual(vocab["tags"], {"a": 2, "b": 1})
        self.assertEqual(vocab["kv"], {"pi": {"3-26": 1, "4-26": 1}})


if __name__ == "__main__":
    unittest.main()
