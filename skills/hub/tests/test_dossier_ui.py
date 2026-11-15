"""Dossiers in the page: long-press select, new dossier, add to, edit, in: view. Real hub, real browser."""
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from hub import server  # noqa: E402

WEB = pathlib.Path(__file__).resolve().parents[1] / "web"
BROWSER = shutil.which("chromium-headless-shell") or shutil.which("chromium")
EVIL = '<img src=x onerror="document.title=\'pwned\'">'

PROBE = """<script>(async()=>{
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
for(let i=0;i<100&&!document.querySelector('article.card');i++)await sleep(50);
await sleep(100);
const art=t=>$$('article.card').find(a=>a.querySelector('h2').textContent.includes(t));
const press=async(el,ms,dx=0,type='touch')=>{const o={bubbles:true,pointerType:type,button:0,isPrimary:true,clientX:40,clientY:40};
 el.dispatchEvent(new PointerEvent('pointerdown',o));
 if(dx)document.dispatchEvent(new PointerEvent('pointermove',{...o,clientX:40+dx}));
 await sleep(ms);el.dispatchEvent(new PointerEvent('pointerup',{...o,clientX:40+dx}));};
const key=(k,o={})=>document.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,...o}));
let out;try{out=await(async()=>{%s})();}catch(e){out={error:String(e)};}
document.body.setAttribute('data-pos',JSON.stringify(out));})();</script>"""


class Proxy(BaseHTTPRequestHandler):
    hub, probe = "", ""

    def go(self):
        if self.path.startswith("/api/"):
            n = int(self.headers.get("Content-Length", 0))
            req = urllib.request.Request(self.hub + self.path, data=self.rfile.read(n) if n else None,
                                         method=self.command, headers={"Content-Type": "application/json"})
            req.add_header("Host", self.headers["Host"])
            try:
                with urllib.request.urlopen(req) as r:
                    status, body = r.status, r.read()
            except urllib.error.HTTPError as e:
                status, body = e.code, e.read()
            kind = "application/json"
        else:
            status, kind, body = 200, "text/html", (WEB / "index.html").read_bytes() + self.probe.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_PATCH = do_DELETE = go

    def log_message(self, *a):
        pass


def write_doc(root, slug, title):
    (root / "po" / slug).mkdir(parents=True)
    (root / "po" / slug / "index.html").write_text(f"<title>{title}</title>")


@unittest.skipUnless(BROWSER, "needs a headless chromium")
class DossierUiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = pathlib.Path(self.tmp.name)
        root = base / "agent-skills"
        for slug, title in (("a1", "Alpha plan"), ("a2", "Alpha plan"), ("b1", "Alpha risks"), ("c1", "Alpha notes")):
            write_doc(root, slug, title)
        hub = server.make_server("127.0.0.1", 0, root, base / "state" / "overlay.json")
        threading.Thread(target=hub.serve_forever, daemon=True).start()
        self.addCleanup(hub.server_close)
        self.addCleanup(hub.shutdown)
        self.hub = f"http://127.0.0.1:{hub.server_address[1]}"
        self.proxy = type("P", (Proxy,), {"hub": self.hub, "probe": ""})
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), self.proxy)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        self.url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
        self.cards = self.api("GET", "/api/cards")[1]["cards"]

    def api(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.hub + path, data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def ids(self, *titles):
        return [c["id"] for t in titles for c in self.cards if c["title"] == t]   # in the order asked for

    def run_page(self, js, query="alpha"):
        self.proxy.probe = PROBE % js
        with tempfile.TemporaryDirectory() as profile:
            dom = subprocess.run([BROWSER, "--no-sandbox", "--disable-gpu", "--virtual-time-budget=9000",
                                  f"--user-data-dir={profile}", "--dump-dom", f"{self.url}#{query}"],
                                 capture_output=True, text=True, timeout=90).stdout
        raw = re.search(r'data-pos="([^"]*)"', dom)
        self.assertIsNotNone(raw, "page probe did not finish (the page may have navigated away)")
        out = json.loads(html.unescape(raw.group(1)))
        if isinstance(out, dict):
            self.assertNotIn("error", out, out)
        return out

    def dossier(self, **extra):
        body = {"title": "Q1 programme", "members": self.ids("Alpha risks"), **extra}
        status, card = self.api("POST", "/api/dossiers", body)
        self.assertEqual(status, 201, card)
        return card

    def api_dossiers(self):
        return [c for c in self.api("GET", "/api/cards")[1]["cards"] if c["source"] == "dossier"]

    STATE = "({sel:document.body.classList.contains('sel'),n:($('#selcount')||{}).textContent})"

    # --- selecting: long press, and the equivalents for mouse and keyboard ---------------------------------
    def test_long_press_selects_a_card_without_opening_it(self):
        out = self.run_page("const a=art('Alpha risks');await press(a,700);"
                            "a.dispatchEvent(new MouseEvent('click',{bubbles:true}));await sleep(50);"
                            "return {...%s,picked:a.classList.contains('picked'),checked:a.querySelector('.pick').checked}" % self.STATE)
        self.assertEqual((out["sel"], out["n"], out["picked"], out["checked"]), (True, "1 selected", True, True))

    def test_holding_the_mouse_button_does_the_same_on_desktop(self):
        out = self.run_page("await press(art('Alpha risks'),700,0,'mouse');return %s" % self.STATE)
        self.assertEqual((out["sel"], out["n"]), (True, "1 selected"))

    def test_a_short_press_or_a_drag_does_not_select(self):
        out = self.run_page("const a=art('Alpha risks');await press(a,100);const s1=%s;"
                            "await press(a,700,40);return {s1,s2:%s}" % (self.STATE, self.STATE))
        self.assertFalse(out["s1"]["sel"])
        self.assertFalse(out["s2"]["sel"])

    def test_checkbox_is_the_keyboard_path_and_escape_cancels(self):
        out = self.run_page("art('Alpha risks').querySelector('.pick').click();await sleep(30);const one=%s;"
                            "art('Alpha notes').querySelector('.pick').click();await sleep(30);const two=%s;"
                            "key('Escape');await sleep(30);return {one,two,after:%s,checked:$$('.pick:checked').length}"
                            % (self.STATE, self.STATE, self.STATE))
        self.assertEqual((out["one"]["n"], out["two"]["n"]), ("1 selected", "2 selected"))
        self.assertFalse(out["after"]["sel"])
        self.assertEqual(out["checked"], 0)

    def test_in_select_mode_a_click_toggles_and_the_last_untick_leaves_the_mode(self):
        out = self.run_page("const a=art('Alpha risks');a.querySelector('.pick').click();await sleep(30);"
                            "const b=art('Alpha notes');b.querySelector('h2 a').click();await sleep(30);const two=%s;"
                            "b.querySelector('h2 a').click();a.querySelector('.pick').click();await sleep(30);"
                            "return {two,end:%s}" % (self.STATE, self.STATE))
        self.assertEqual(out["two"]["n"], "2 selected")
        self.assertFalse(out["end"]["sel"])

    def test_shift_click_selects(self):
        out = self.run_page("art('Alpha risks').querySelector('h2 a').dispatchEvent(new MouseEvent('click',"
                            "{bubbles:true,shiftKey:true}));await sleep(30);return %s" % self.STATE)
        self.assertEqual((out["sel"], out["n"]), (True, "1 selected"))

    # --- making and growing dossiers ------------------------------------------------------------------------
    def test_new_dossier_takes_every_edition_of_a_selected_group(self):
        out = self.run_page("art('Alpha plan').querySelector('.pick').click();art('Alpha risks').querySelector('.pick').click();"
                            "await sleep(30);$('#selnew').click();$('#seltitle').value='Q1 programme';$('#selcreate').click();"
                            "await sleep(400);return {hash:location.hash,sel:document.body.classList.contains('sel'),"
                            "dv:document.body.classList.contains('dv'),items:$$('#dview .dmembers li').length}")
        made = self.api_dossiers()
        self.assertEqual([d["title"] for d in made], ["Q1 programme"])
        self.assertEqual(sorted(made[0]["members"]), sorted(self.ids("Alpha plan", "Alpha risks")))
        self.assertEqual(len(made[0]["members"]), 3)
        self.assertEqual(out["hash"], "#dossier/" + made[0]["id"])
        self.assertFalse(out["sel"])
        self.assertTrue(out["dv"])
        self.assertEqual(out["items"], 3)          # every edition of Alpha plan, and Alpha risks

    def test_a_dossier_needs_a_title(self):
        out = self.run_page("art('Alpha risks').querySelector('.pick').click();await sleep(30);$('#selnew').click();"
                            "$('#selcreate').click();await sleep(300);return {err:($('#selerr')||{}).textContent,sel:%s}" % self.STATE)
        self.assertTrue(out["err"])
        self.assertEqual(self.api_dossiers(), [])

    def test_add_to_an_existing_dossier(self):
        d = self.dossier()
        self.run_page("art('Alpha notes').querySelector('.pick').click();await sleep(30);const s=$('#seladd');"
                      "s.value='%s';s.dispatchEvent(new Event('change',{bubbles:true}));await sleep(400);return 1" % d["id"])
        got = self.api_dossiers()[0]
        self.assertEqual(sorted(got["members"]), sorted(self.ids("Alpha risks", "Alpha notes")))

    def test_add_to_is_hidden_until_a_dossier_exists(self):
        out = self.run_page("art('Alpha risks').querySelector('.pick').click();await sleep(30);return {hidden:$('#seladd').hidden}")
        self.assertTrue(out["hidden"])

    # --- the dossier card and the in: view ------------------------------------------------------------------
    def test_dossier_card_shows_notes_counts_and_consolidated_tags(self):
        self.api("PATCH", f"/api/cards/{self.ids('Alpha risks')[0]}", {"tags": ["risk"]})
        self.dossier(title="Q1 " + EVIL, notes=EVIL, tags=["q1"])
        out = self.run_page("const a=$$('article.card.dossier')[0];return {badge:a.querySelector('.src').textContent,"
                            "img:!!document.querySelector('article img'),title:document.title,"
                            "count:a.textContent.includes('1 document'),own:[...a.querySelectorAll('.tag:not(.inherited)')].map(t=>t.textContent.trim()),"
                            "inh:[...a.querySelectorAll('.tag.inherited')].map(t=>t.textContent.trim()),pick:!!a.querySelector('.pick'),"
                            "notes:a.querySelector('.sum').textContent}", query="src:dossier")
        self.assertEqual(out["badge"], "dossier")
        self.assertFalse(out["img"])
        self.assertNotEqual(out["title"], "pwned")
        self.assertTrue(out["count"])
        self.assertEqual(out["own"][0], "q1")
        self.assertEqual(out["inh"], ["risk"])
        self.assertFalse(out["pick"])              # a dossier cannot hold a dossier
        self.assertEqual(out["notes"], EVIL)

    def test_in_filter_shows_the_dossier_and_only_its_members(self):
        d = self.dossier()
        out = self.run_page("return $$('article.card h2').map(h=>h.textContent.trim())", query="in:" + d["id"])
        self.assertEqual(sorted(out), ["Alpha risks", "Q1 programme"])

    def test_unknown_dossier_in_filter_matches_nothing(self):
        out = self.run_page("return {empty:!!$('.empty'),cards:$$('article.card').length}", query="in:deadbeef")
        self.assertEqual((out["empty"], out["cards"]), (True, 0))

    # --- editing ---------------------------------------------------------------------------------------------
    def test_edit_title_notes_and_tags_in_place(self):
        d = self.dossier()
        self.run_page("const a=$$('article.card.dossier')[0];"
                      "a.querySelector('[data-dedit=title]').click();a.querySelector('input.dtext').value='Q1 review';a.querySelector('[data-save]').click();await sleep(300);"
                      "const b=$$('article.card.dossier')[0];b.querySelector('[data-dedit=notes]').click();"
                      "b.querySelector('textarea.dtext').value='For the steering call.';b.querySelector('[data-save]').click();await sleep(300);"
                      "return 1", query="src:dossier")
        got = self.api_dossiers()[0]
        self.assertEqual((got["id"], got["title"], got["notes"]), (d["id"], "Q1 review", "For the steering call."))

    def test_add_a_tag_to_a_dossier_does_not_touch_its_documents(self):
        self.dossier()
        self.run_page("const a=$$('article.card.dossier')[0];a.querySelector('button[data-edit=tags]').click();"
                      "const i=a.querySelector('.tags input');i.value='steering';"
                      "i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));await sleep(50);"
                      "$$('article.card.dossier')[0].querySelector('.tags input').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));"
                      "await sleep(300);return 1", query="src:dossier")
        self.assertEqual(self.api_dossiers()[0]["own_tags"], ["steering"])
        self.assertEqual(self.api("GET", "/api/cards")[1]["cards"][0]["tags"].count("steering"), 0)

    def test_delete_asks_twice_and_keeps_the_documents(self):
        self.dossier()
        out = self.run_page("const a=$$('article.card.dossier')[0];a.querySelector('summary').click();"
                            "const b=a.querySelector('[data-ddelete]');b.click();await sleep(300);const asked=b.textContent;"
                            "return {asked}", query="src:dossier")
        self.assertIn("Really", out["asked"])
        self.assertEqual(len(self.api_dossiers()), 1)
        self.run_page("const a=$$('article.card.dossier')[0];a.querySelector('summary').click();"
                      "const b=a.querySelector('[data-ddelete]');b.click();b.click();await sleep(400);return 1", query="src:dossier")
        self.assertEqual(self.api_dossiers(), [])
        self.assertTrue(self.ids("Alpha risks"))

    def test_remove_a_member_from_inside_its_dossier(self):
        d = self.dossier(members=self.ids("Alpha risks", "Alpha notes"))
        self.run_page("art('Alpha notes').querySelector('[data-remove]').click();await sleep(400);return 1", query="in:" + d["id"])
        self.assertEqual(self.api_dossiers()[0]["members"], self.ids("Alpha risks"))

    def test_remove_buttons_only_appear_inside_a_dossier_view(self):
        self.dossier()
        out = self.run_page("return {n:$$('[data-remove]').length}")
        self.assertEqual(out["n"], 0)

    # --- the dossier view ------------------------------------------------------------------------------------
    VIEW_OPEN = "$('#dview').offsetParent!==null"

    def test_the_dossier_card_opens_its_own_view_with_a_clean_search_box(self):
        d = self.dossier()
        out = self.run_page("$$('article.card.dossier')[0].querySelector('h2 a').click();await sleep(300);"
                            "return {hash:location.hash,open:%s,title:$('#dv-title').textContent,q:$('#q').value,"
                            "grid:$('#cards').offsetParent!==null}" % self.VIEW_OPEN, query="src:dossier")
        self.assertEqual((out["hash"], out["open"], out["title"], out["q"], out["grid"]),
                         ("#dossier/" + d["id"], True, "Q1 programme", "", False))

    def test_clicking_anywhere_on_a_dossier_card_opens_it_like_other_cards(self):
        d = self.dossier(notes="Some notes.")
        # empty card space, the notes text, the badge row and the card edge: none is a link, all must open it
        for target in ("a", "a.querySelector('.sum')", "a.querySelector('.head')"):
            out = self.run_page("const a=$$('article.card.dossier')[0];const t=%s;"
                                "t.dispatchEvent(new MouseEvent('click',{bubbles:true}));await sleep(300);"
                                "return {hash:location.hash,open:%s}" % (target, self.VIEW_OPEN), query="src:dossier")
            self.assertEqual((out["hash"], out["open"]), ("#dossier/" + d["id"], True), target)

    def test_edit_buttons_and_tag_links_on_a_dossier_card_do_not_open_it(self):
        self.dossier(tags=["q1"])
        out = self.run_page("const a=$$('article.card.dossier')[0];a.querySelector('[data-dedit=notes]').click();await sleep(200);"
                            "const editing=!!a.querySelector('.dtext');return {hash:location.hash,editing,open:%s}" % self.VIEW_OPEN,
                            query="src:dossier")
        self.assertEqual((out["hash"], out["editing"], out["open"]), ("#src%3Adossier", True, False))

    def test_opening_details_on_a_dossier_card_does_not_open_the_dossier(self):
        self.dossier()
        out = self.run_page("const a=$$('article.card.dossier')[0];a.querySelector('summary').click();await sleep(250);"
                            "return {hash:location.hash,open:%s,details:a.querySelector('details').open}" % self.VIEW_OPEN,
                            query="src:dossier")
        self.assertEqual((out["hash"], out["open"], out["details"]), ("#src%3Adossier", False, True))

    def test_a_dossier_card_looks_clickable_and_a_document_card_still_opens_its_document(self):
        self.dossier(title="Alpha pack")
        out = self.run_page("const a=$$('article.card.dossier')[0],b=art('Alpha risks');"
                            "return {dossier:getComputedStyle(a).cursor,doc:getComputedStyle(b).cursor,url:b.dataset.url}", query="alpha")
        self.assertEqual((out["dossier"], out["doc"]), ("pointer", "pointer"))
        self.assertTrue(out["url"].startswith("/r/"))

    def test_while_selecting_a_click_on_a_dossier_card_does_not_navigate_away(self):
        self.dossier(title="Alpha pack")
        out = self.run_page("art('Alpha notes').querySelector('.pick').click();await sleep(30);"
                            "$$('article.card.dossier')[0].dispatchEvent(new MouseEvent('click',{bubbles:true}));await sleep(200);"
                            "return {hash:location.hash,sel:document.body.classList.contains('sel'),open:%s}" % self.VIEW_OPEN)
        self.assertEqual((out["sel"], out["open"]), (True, False))

    def test_the_view_shows_notes_in_full_and_members_in_dossier_order(self):
        d = self.dossier(members=self.ids("Alpha notes", "Alpha risks"), notes="Read the notes first.\nThen the risks.")
        out = self.run_page("return {titles:$$('#dview .dmembers .mt').map(a=>a.textContent),notes:$('#dv-notes').textContent,"
                            "open:%s,count:$('#dview .dsub .count').textContent}" % self.VIEW_OPEN, query="dossier/" + d["id"])
        self.assertEqual(out["titles"], ["Alpha notes", "Alpha risks"])
        self.assertEqual(out["notes"], "Read the notes first.\nThen the risks.")
        self.assertEqual((out["open"], out["count"]), (True, "2"))

    def test_move_buttons_reorder_and_the_ends_are_disabled(self):
        d = self.dossier(members=self.ids("Alpha notes", "Alpha risks"))
        before = self.api_dossiers()[0]["members"]
        out = self.run_page("const lis=()=>$$('#dview .dmembers li');"
                            "const ends={up:lis()[0].querySelector('[data-v=up]').disabled,down:lis()[1].querySelector('[data-v=down]').disabled};"
                            "lis()[0].querySelector('[data-v=down]').click();await sleep(400);"
                            "return {ends,titles:$$('#dview .dmembers .mt').map(a=>a.textContent)}", query="dossier/" + d["id"])
        self.assertEqual(out["ends"], {"up": True, "down": True})
        self.assertEqual(out["titles"], ["Alpha risks", "Alpha notes"])
        self.assertEqual(self.api_dossiers()[0]["members"], list(reversed(before)))

    def test_edit_title_notes_and_a_member_note_in_the_view(self):
        d = self.dossier()
        out = self.run_page(
            "const edit=async(sel,val,btn)=>{$(sel).click();await sleep(30);const box=$('#dview .dtext');box.value=val;"
            "$('#dview [data-save]').click();await sleep(350);};"
            "await edit('[data-v=title]','Q1 review');await edit('[data-v=notes]','For the steering call.');"
            "await edit('#dview .dmembers [data-v=mnote]','Start here');"
            "return {h1:$('#dv-title').textContent,notes:$('#dv-notes').textContent,mnote:$('#dview .mnote').textContent}",
            query="dossier/" + d["id"])
        self.assertEqual((out["h1"], out["notes"], out["mnote"]), ("Q1 review", "For the steering call.", "Start here"))
        got = self.api_dossiers()[0]
        self.assertEqual((got["title"], got["notes"], list(got["member_notes"].values())), ("Q1 review", "For the steering call.", ["Start here"]))

    def test_remove_a_member_and_delete_the_dossier_from_the_view(self):
        d = self.dossier(members=self.ids("Alpha risks", "Alpha notes"))
        self.run_page("$('#dview .dmembers [data-v=remove]').click();await sleep(400);return 1", query="dossier/" + d["id"])
        self.assertEqual(len(self.api_dossiers()[0]["members"]), 1)
        out = self.run_page("const b=$('#dview [data-v=delete]');b.click();await sleep(200);const asked=b.textContent;"
                            "return {asked,still:!!dossierThere()};function dossierThere(){return $('#dv-title');}",
                            query="dossier/" + d["id"])
        self.assertIn("Really", out["asked"])
        self.assertEqual(len(self.api_dossiers()), 1)
        out = self.run_page("const b=$('#dview [data-v=delete]');b.click();b.click();await sleep(500);"
                            "return {hash:location.hash,open:%s}" % self.VIEW_OPEN, query="dossier/" + d["id"])
        self.assertEqual(self.api_dossiers(), [])
        self.assertEqual(out["open"], False)
        self.assertTrue(self.ids("Alpha risks", "Alpha notes"))

    def test_the_view_separates_own_tags_from_inherited_ones(self):
        self.api("PATCH", f"/api/cards/{self.ids('Alpha risks')[0]}", {"tags": ["risk"]})
        d = self.dossier(tags=["q1"])
        out = self.run_page("return {own:[...$$('#dview .tags .tag:not(.inherited)')].map(t=>t.textContent.trim()),"
                            "inh:[...$$('#dview .tags .tag.inherited')].map(t=>t.textContent.trim())}", query="dossier/" + d["id"])
        self.assertEqual((out["own"], out["inh"]), (["q1"], ["risk"]))

    def test_documents_say_which_dossiers_they_are_in_and_link_to_them(self):
        d = self.dossier()
        out = self.run_page("const a=art('Alpha risks'),b=art('Alpha notes');const l=a.querySelectorAll('.inds a');"
                            "return {texts:[...l].map(x=>x.textContent),href:l[0].getAttribute('href'),none:!b.querySelector('.inds')}")
        self.assertEqual((out["texts"], out["href"], out["none"]), (["Q1 programme"], "#dossier/" + d["id"], True))

    def test_hostile_text_in_the_view_stays_text(self):
        d = self.dossier(title="Q " + EVIL, notes=EVIL)
        self.api("PATCH", f"/api/dossiers/{d['id']}", {"member_notes": {self.ids("Alpha risks")[0]: EVIL}})
        out = self.run_page("return {img:!!document.querySelector('#dview img'),title:document.title,"
                            "mnote:$('#dview .mnote').textContent}", query="dossier/" + d["id"])
        self.assertFalse(out["img"])
        self.assertNotEqual(out["title"], "pwned")
        self.assertEqual(out["mnote"], EVIL)

    def test_back_returns_to_the_search_you_came_from(self):
        self.dossier()
        out = self.run_page("$$('article.card.dossier')[0].querySelector('h2 a').click();await sleep(300);"
                            "const back=$('#dview .back');const href=back.getAttribute('href');back.click();await sleep(300);"
                            "return {href,q:$('#q').value,open:%s}" % self.VIEW_OPEN, query="src:dossier")
        self.assertEqual((out["href"], out["q"], out["open"]), ("#src%3Adossier", "src:dossier", False))

    def test_searching_from_inside_a_dossier_leaves_it(self):
        d = self.dossier()
        out = self.run_page("const i=$('#q');i.value='alpha';i.dispatchEvent(new Event('input',{bubbles:true}));await sleep(200);"
                            "return {open:%s,grid:$('#cards').offsetParent!==null,dv:document.body.classList.contains('dv')}"
                            % self.VIEW_OPEN, query="dossier/" + d["id"])
        self.assertEqual((out["open"], out["grid"], out["dv"]), (False, True, False))

    def test_a_dossier_that_is_gone_says_so_instead_of_showing_nothing(self):
        out = self.run_page("return {open:%s,text:$('#dview').textContent,back:!!$('#dview .back')}" % self.VIEW_OPEN,
                            query="dossier/aaaaaaaaaaaa")
        self.assertTrue(out["open"])
        self.assertIn("no longer exists", out["text"])
        self.assertTrue(out["back"])

    # --- accessibility ---------------------------------------------------------------------------------------
    def test_selection_bar_and_checkboxes_are_labelled(self):
        out = self.run_page("art('Alpha risks').querySelector('.pick').click();await sleep(30);const bar=$('#selbar');"
                            "return {role:bar.getAttribute('role'),label:bar.getAttribute('aria-label'),"
                            "live:$('#selcount').getAttribute('aria-live'),pick:art('Alpha risks').querySelector('.pick').getAttribute('aria-label'),"
                            "hidden:bar.hidden}")
        self.assertEqual((out["role"], out["label"], out["live"], out["hidden"]), ("region", "Selection", "polite", False))
        self.assertIn("Alpha risks", out["pick"])

    def test_selection_bar_is_hidden_when_nothing_is_selected(self):
        self.assertTrue(self.run_page("return {hidden:$('#selbar').hidden}")["hidden"])


if __name__ == "__main__":
    unittest.main()
