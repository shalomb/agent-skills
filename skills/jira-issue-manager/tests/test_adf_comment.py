import json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import adf_comment as A

EXAMPLE = os.path.join(HERE, "..", "templates", "status-decision.example.json")


def types(node):
    """All node types in a document, depth first."""
    out = [node.get("type")]
    for child in node.get("content", []):
        out += types(child)
    return out


def minimal(**extra):
    spec = {"issue": "ABC-1", "headline": "STATUS · ok", "intro": "Hello.",
            "summary_table": {"head": ["Area", "Result"], "rows": [["A", "B"]]},
            "decisions": "Approve."}
    spec.update(extra)
    return spec


class Inline(unittest.TestCase):
    def test_plain_text_is_one_node(self):
        self.assertEqual(A.inline("just text"), [{"type": "text", "text": "just text"}])

    def test_bold_code_and_link_get_marks(self):
        nodes = A.inline("a **b** `c` [d](https://x.y)")
        marks = {n["text"]: [m["type"] for m in n.get("marks", [])] for n in nodes}
        self.assertEqual(marks["b"], ["strong"])
        self.assertEqual(marks["c"], ["code"])
        self.assertEqual(marks["d"], ["link"])
        link = [n for n in nodes if n["text"] == "d"][0]["marks"][0]
        self.assertEqual(link["attrs"]["href"], "https://x.y")
        self.assertEqual("".join(n["text"] for n in nodes), "a b c d")

    def test_markup_inside_code_is_literal(self):
        self.assertEqual(A.inline("`**x**`")[0]["text"], "**x**")


class Validate(unittest.TestCase):
    def test_missing_required_slots_are_named(self):
        with self.assertRaises(A.SpecError) as err:
            A.build({"issue": "ABC-1"})
        for slot in ("headline", "intro", "summary_table", "decisions"):
            self.assertIn(slot, str(err.exception))

    def test_unknown_block_kind_is_refused(self):
        spec = minimal(sections=[{"title": "S", "blocks": [{"kind": "video", "value": "x"}]}])
        with self.assertRaises(A.SpecError) as err:
            A.build(spec)
        self.assertIn("video", str(err.exception))

    def test_table_rows_must_match_the_head(self):
        spec = minimal(summary_table={"head": ["A", "B"], "rows": [["only one"]]})
        with self.assertRaises(A.SpecError):
            A.build(spec)


class Build(unittest.TestCase):
    def test_top_part_order(self):
        doc = A.build(minimal(must_do=["one", "two"]))
        kinds = [n["type"] for n in doc["content"]]
        self.assertEqual(kinds, ["paragraph", "paragraph", "table", "paragraph", "bulletList", "paragraph"])
        self.assertEqual(doc["content"][0]["content"][0]["marks"], [{"type": "strong"}])

    def test_mention_node_only_with_an_account_id(self):
        self.assertNotIn("mention", types(A.build(minimal(mention="Ann Lee"))))
        doc = A.build(minimal(mention="Ann Lee"), mention_id="712020:abc")
        mention = [n for n in doc["content"][1]["content"] if n["type"] == "mention"][0]
        self.assertEqual(mention["attrs"], {"id": "712020:abc", "text": "@Ann Lee"})

    def test_sections_are_folded_after_a_rule(self):
        spec = minimal(sections=[
            {"title": "T1", "blocks": [{"kind": "para", "value": "p"},
                                       {"kind": "list", "value": ["a", "b"]},
                                       {"kind": "table", "value": {"head": ["H"], "rows": [["r"]]}},
                                       {"kind": "code", "value": "ls", "lang": "bash"}]},
            {"title": "T2", "blocks": [{"kind": "para", "value": "q"}]}])
        doc = A.build(spec)
        self.assertEqual(doc["content"][-3]["type"], "rule")
        folds = [n for n in doc["content"] if n["type"] == "expand"]
        self.assertEqual([f["attrs"]["title"] for f in folds], ["T1", "T2"])
        self.assertEqual([n["type"] for n in folds[0]["content"]], ["paragraph", "bulletList", "table", "codeBlock"])
        self.assertEqual(folds[0]["content"][3]["attrs"]["language"], "bash")

    def test_table_header_cells_are_bold(self):
        doc = A.build(minimal())
        head = doc["content"][2]["content"][0]["content"]
        self.assertTrue(all(c["type"] == "tableHeader" for c in head))
        self.assertEqual(head[0]["content"][0]["content"][0]["marks"], [{"type": "strong"}])


class Fallback(unittest.TestCase):
    def test_without_expand_keeps_content_under_headings(self):
        spec = minimal(sections=[{"title": "T1", "blocks": [{"kind": "para", "value": "p"}]}])
        flat = A.without_expand(A.build(spec))
        self.assertNotIn("expand", types(flat))
        heads = [n for n in flat["content"] if n["type"] == "heading"]
        self.assertEqual(heads[0]["content"][0]["text"], "T1")
        self.assertIn("paragraph", [n["type"] for n in flat["content"][flat["content"].index(heads[0]) + 1:]])


class Preview(unittest.TestCase):
    def test_decisions_label_is_bold_without_the_trailing_space(self):
        md = A.preview(A.build(minimal()))
        self.assertIn("**Decisions for you:** Approve.", md)
    def test_markdown_shows_folds_tables_and_marks(self):
        spec = minimal(sections=[{"title": "T1", "blocks": [{"kind": "para", "value": "a **b** [l](https://u)"}]}])
        md = A.preview(A.build(spec))
        self.assertIn("<details><summary>T1</summary>", md)
        self.assertIn("| **Area** | **Result** |", md)
        self.assertIn("**b**", md)
        self.assertIn("[l](https://u)", md)


class Readback(unittest.TestCase):
    def test_counts_match_when_jira_keeps_every_node(self):
        doc = A.build(minimal(sections=[{"title": "T", "blocks": [{"kind": "para", "value": "x"}]}]))
        self.assertEqual(A.compare(doc, json.loads(json.dumps(doc))), [])

    def test_a_dropped_node_type_is_reported(self):
        doc = A.build(minimal(sections=[{"title": "T", "blocks": [{"kind": "para", "value": "x"}]}]))
        self.assertIn("expand", " ".join(A.compare(doc, A.without_expand(doc))))

    def test_jira_merging_adjacent_text_nodes_is_not_a_difference(self):
        doc = A.build(minimal(mention="Ann Lee"))
        self.assertGreater(len(doc["content"][1]["content"]), 1)
        got = json.loads(json.dumps(doc))
        intro = got["content"][1]
        intro["content"] = [{"type": "text", "text": "".join(n["text"] for n in intro["content"])}]
        self.assertEqual(A.compare(doc, got), [])


class Example(unittest.TestCase):
    def test_example_has_the_status_decision_shape(self):
        with open(EXAMPLE) as f:
            doc = A.build(json.load(f), mention_id="712020:x")
        top = [n["type"] for n in doc["content"]]
        self.assertEqual(top.count("expand"), 7)
        self.assertEqual(top.count("table"), 1)
        self.assertEqual(top.count("bulletList"), 1)
        self.assertEqual(top.count("rule"), 1)
        self.assertIn("mention", types(doc))


class Cli(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()
        self.spec = os.path.join(self.dir, "spec.json")
        with open(self.spec, "w") as f:
            json.dump(minimal(), f)
        self.calls = []

    def fake_api(self, method, path, body=None):
        self.calls.append((method, path))
        if method == "POST":
            return {"id": "99"}
        return {"body": body or {"type": "doc", "content": []}}

    def test_default_is_a_dry_run(self):
        rc = A.main([self.spec, "--out", self.dir], api=self.fake_api)
        self.assertEqual(rc, 0)
        self.assertEqual(self.calls, [])
        self.assertTrue(os.path.exists(os.path.join(self.dir, "comment.json")))
        self.assertTrue(os.path.exists(os.path.join(self.dir, "preview.md")))

    def test_post_without_a_jira_url_stops_before_any_call(self):
        env = os.environ.pop("JIRA_BASE_URL", None)
        try:
            rc = A.main([self.spec, "--out", self.dir, "--post"], api=self.fake_api)
        finally:
            if env is not None:
                os.environ["JIRA_BASE_URL"] = env
        self.assertEqual(rc, 2)
        self.assertEqual(self.calls, [])

    def test_post_sends_once_and_reads_back(self):
        posted = {}

        def api(method, path, body=None):
            self.calls.append((method, path))
            if method == "POST":
                posted["doc"] = body["body"]
                return {"id": "99"}
            return {"body": posted["doc"]}

        rc = A.main([self.spec, "--out", self.dir, "--post", "--base", "https://jira.example"], api=api)
        self.assertEqual(rc, 0)
        self.assertEqual(self.calls, [("POST", "/rest/api/3/issue/ABC-1/comment"),
                                      ("GET", "/rest/api/3/issue/ABC-1/comment/99")])


if __name__ == "__main__":
    unittest.main()
