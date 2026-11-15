"""Dossiers: user-made collections of cards, over the real hub API on a free loopback port."""
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from hub import dossiers, server  # noqa: E402


def write_doc(root, slug, title):
    (root / "po" / slug).mkdir(parents=True)
    (root / "po" / slug / "index.html").write_text(f"<title>{title}</title>")


class DossierApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.root = base / "agent-skills"
        write_doc(self.root, "plan", "PI plan")
        write_doc(self.root, "risks", "Risk log")
        write_doc(self.root, "notes", "Meeting notes")
        self.state = base / "state"
        self.httpd = server.make_server("127.0.0.1", 0, self.root, self.state / "overlay.json")
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.ids = {c["title"]: c["id"] for c in self.call("GET", "/api/cards")[1]["cards"]}

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def make(self, title="Q1 programme", members=("PI plan", "Risk log"), **extra):
        status, card = self.call("POST", "/api/dossiers",
                                 {"title": title, "members": [self.ids[m] for m in members], **extra})
        self.assertEqual(status, 201, card)
        return card

    def card(self, cid):
        return next(c for c in self.call("GET", "/api/cards")[1]["cards"] if c["id"] == cid)

    def test_create_makes_a_dossier_card_listing_its_members(self):
        d = self.make(notes="Everything for the Q1 review.")
        self.assertEqual((d["source"], d["title"], d["notes"]), ("dossier", "Q1 programme", "Everything for the Q1 review."))
        self.assertEqual(sorted(d["members"]), sorted([self.ids["PI plan"], self.ids["Risk log"]]))
        self.assertEqual(d["kv"], {})
        self.assertEqual(self.card(d["id"])["summary"], "Everything for the Q1 review.")

    def test_tags_are_consolidated_from_members_plus_the_dossiers_own(self):
        self.call("PATCH", f"/api/cards/{self.ids['PI plan']}", {"tags": ["takos"]})
        self.call("PATCH", f"/api/cards/{self.ids['Risk log']}", {"tags": ["risk", "takos"]})
        d = self.make(tags=["q1"])
        self.assertEqual(d["own_tags"], ["q1"])
        self.assertEqual(d["tags"], ["q1", "takos", "risk"])      # own first, then inherited once each
        self.call("PATCH", f"/api/cards/{self.ids['PI plan']}", {"tags": ["takos", "late"]})
        self.assertIn("late", self.card(d["id"])["tags"])         # a member's change shows up with no copying

    def test_a_document_can_belong_to_several_dossiers(self):
        a, b = self.make("One"), self.make("Two", members=("PI plan", "Meeting notes"))
        self.assertIn(self.ids["PI plan"], self.card(a["id"])["members"])
        self.assertIn(self.ids["PI plan"], self.card(b["id"])["members"])

    def test_edit_title_notes_own_tags_and_members(self):
        d = self.make()
        status, c = self.call("PATCH", f"/api/dossiers/{d['id']}",
                              {"title": "Q1 review", "notes": "Updated.", "tags": ["q1", "review"],
                               "add": [self.ids["Meeting notes"]], "remove": [self.ids["Risk log"]]})
        self.assertEqual(status, 200, c)
        self.assertEqual((c["title"], c["notes"], c["own_tags"]), ("Q1 review", "Updated.", ["q1", "review"]))
        self.assertEqual(sorted(c["members"]), sorted([self.ids["PI plan"], self.ids["Meeting notes"]]))

    def test_notes_are_plain_text_stored_verbatim(self):
        d = self.make(notes='<img src=x onerror="alert(1)">')
        self.assertEqual(self.card(d["id"])["notes"], '<img src=x onerror="alert(1)">')

    def test_bad_input_is_refused_with_a_400(self):
        pid = self.ids["PI plan"]
        for body in ({"members": [pid]}, {"title": "  ", "members": [pid]}, {"title": "x", "members": []},
                     {"title": "x", "members": ["nope"]}, {"title": "x", "members": [pid], "tags": ["two words"]},
                     {"title": "x", "members": [pid], "notes": "n" * 2001}, {"title": "x" * 121, "members": [pid]},
                     {"title": "x", "members": [pid], "colour": "red"}):
            self.assertEqual(self.call("POST", "/api/dossiers", body)[0], 400, body)

    def test_a_dossier_cannot_contain_a_dossier(self):
        d = self.make()
        self.assertEqual(self.call("POST", "/api/dossiers", {"title": "Nested", "members": [d["id"]]})[0], 400)
        self.assertEqual(self.call("PATCH", f"/api/dossiers/{d['id']}", {"add": [d["id"]]})[0], 400)

    def test_removing_the_last_member_is_allowed_and_keeps_the_dossier(self):
        d = self.make(members=("PI plan",))
        status, c = self.call("PATCH", f"/api/dossiers/{d['id']}", {"remove": [self.ids["PI plan"]]})
        self.assertEqual((status, c["members"]), (200, []))

    def test_delete_removes_the_dossier_but_not_its_documents(self):
        d = self.make()
        self.assertEqual(self.call("DELETE", f"/api/dossiers/{d['id']}")[0], 200)
        titles = [c["title"] for c in self.call("GET", "/api/cards")[1]["cards"]]
        self.assertNotIn("Q1 programme", titles)
        self.assertIn("PI plan", titles)
        self.assertEqual(self.call("DELETE", f"/api/dossiers/{d['id']}")[0], 404)
        self.assertEqual(self.call("PATCH", f"/api/dossiers/{d['id']}", {"title": "x"})[0], 404)

    def test_tag_edit_on_a_dossier_goes_through_the_dossier_endpoint(self):
        d = self.make()
        status, body = self.call("PATCH", f"/api/cards/{d['id']}", {"tags": ["x"]})
        self.assertEqual(status, 400)
        self.assertIn("/api/dossiers/", body["error"])

    def test_vocabulary_counts_each_tag_once(self):
        self.call("PATCH", f"/api/cards/{self.ids['PI plan']}", {"tags": ["takos"]})
        self.make(tags=["q1"], members=("PI plan",))
        self.assertEqual(self.call("GET", "/api/vocabulary")[1]["tags"], {"takos": 1, "q1": 1})

    def test_cross_site_writes_are_refused(self):
        d = self.make()
        evil = {"Origin": "http://evil.example"}
        self.assertEqual(self.call("POST", "/api/dossiers", {"title": "x", "members": [self.ids["PI plan"]]}, evil)[0], 403)
        self.assertEqual(self.call("PATCH", f"/api/dossiers/{d['id']}", {"title": "x"}, evil)[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/dossiers/{d['id']}", None, evil)[0], 403)

    def test_members_keep_the_order_you_give_them(self):
        d = self.make(members=("PI plan", "Risk log", "Meeting notes"))
        want = [self.ids[t] for t in ("Meeting notes", "PI plan", "Risk log")]
        status, c = self.call("PATCH", f"/api/dossiers/{d['id']}", {"order": want})
        self.assertEqual((status, c["members"]), (200, want))
        self.assertEqual(self.card(d["id"])["members"], want)

    def test_order_must_be_the_same_members_and_a_bad_order_changes_nothing(self):
        d = self.make()
        before = self.card(d["id"])["members"]
        for order in ([before[0]], [before[0], before[0]], [before[0], self.ids["Meeting notes"]]):
            self.assertEqual(self.call("PATCH", f"/api/dossiers/{d['id']}", {"order": order, "title": "Changed"})[0], 400)
        self.assertEqual((self.card(d["id"])["members"], self.card(d["id"])["title"]), (before, "Q1 programme"))

    def test_add_then_order_in_one_edit(self):
        d = self.make(members=("PI plan",))
        full = [self.ids["Meeting notes"], self.ids["PI plan"]]
        status, c = self.call("PATCH", f"/api/dossiers/{d['id']}", {"add": [self.ids["Meeting notes"]], "order": full})
        self.assertEqual((status, c["members"]), (200, full))

    def test_each_member_can_carry_a_one_line_note(self):
        d = self.make()
        pid = self.ids["PI plan"]
        status, c = self.call("PATCH", f"/api/dossiers/{d['id']}", {"member_notes": {pid: "Start here"}})
        self.assertEqual((status, c["member_notes"]), (200, {pid: "Start here"}))
        status, c = self.call("PATCH", f"/api/dossiers/{d['id']}", {"member_notes": {pid: ""}})
        self.assertEqual(c["member_notes"], {})

    def test_a_member_note_for_a_stranger_or_a_long_one_is_refused(self):
        d = self.make()
        pid = self.ids["PI plan"]
        for notes in ({self.ids["Meeting notes"]: "not a member"}, {pid: "x" * 301}, {pid: 5}, ["x"]):
            self.assertEqual(self.call("PATCH", f"/api/dossiers/{d['id']}", {"member_notes": notes})[0], 400, notes)

    def test_removing_a_member_drops_its_note(self):
        d = self.make()
        pid = self.ids["PI plan"]
        self.call("PATCH", f"/api/dossiers/{d['id']}", {"member_notes": {pid: "Start here"}})
        self.call("PATCH", f"/api/dossiers/{d['id']}", {"remove": [pid]})
        self.call("PATCH", f"/api/dossiers/{d['id']}", {"add": [pid]})
        self.assertEqual(self.card(d["id"])["member_notes"], {})

    def test_document_cards_say_which_dossiers_they_are_in(self):
        a, b = self.make("One"), self.make("Two", members=("PI plan", "Meeting notes"))
        plan = self.card(self.ids["PI plan"])
        self.assertEqual(sorted(x["title"] for x in plan["in_dossiers"]), ["One", "Two"])
        self.assertEqual(self.card(self.ids["Meeting notes"])["in_dossiers"], [{"id": b["id"], "title": "Two"}])
        self.call("DELETE", f"/api/dossiers/{a['id']}")
        self.assertEqual([x["title"] for x in self.card(self.ids["PI plan"])["in_dossiers"]], ["Two"])
        self.assertEqual(self.card(self.ids["Risk log"])["in_dossiers"], [])

    def test_dossiers_survive_a_restart(self):
        d = self.make(notes="kept")
        again = dossiers.Dossiers(self.state / "dossiers.json")
        self.assertEqual(again.data[d["id"]]["notes"], "kept")

    def test_members_that_vanished_are_counted_not_listed(self):
        store = dossiers.Dossiers(pathlib.Path(self.tmp.name) / "d2.json")
        made = store.create({"title": "t", "members": ["aaaaaa", "bbbbbb"]}, {"aaaaaa", "bbbbbb"})
        stub = [{"id": "aaaaaa", "tags": ["x"]}]
        card = store.cards(stub)[0]
        self.assertEqual((card["id"], card["members"], card["missing"], card["tags"]), (made["id"], ["aaaaaa"], 1, ["x"]))


if __name__ == "__main__":
    unittest.main()
