"""Offline tests for scripts/roadmap.py: panel markup, JS syntax, forecast propagation, confidence, what-if, and stakeholder brief."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import roadmap

NODE = shutil.which("node")

# Minimal in-memory DOM + browser globals harness to execute roadmap.JS in Node without a browser.
NODE_HARNESS = r"""
const vm = require('vm');
const fs = require('fs');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));

class El {
  constructor(tag, id = '') {
    this.tagName = tag.toUpperCase();
    this.id = id;
    this.className = '';
    this.dataset = {};
    this.style = {};
    this.children = [];
    this.attributes = {};
    this.listeners = {};
    this.checked = false;
    this.value = '';
    this._text = '';
    this._html = '';
    this.classList = {
      _set: new Set(),
      toggle(c, v) { if (v === undefined) { if (this._set.has(c)) this._set.delete(c); else this._set.add(c); } else if (v) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); }
    };
  }
  set textContent(v) { this._text = String(v); this._html = ''; }
  get textContent() {
    if (this._text) return this._text;
    if (this._html) return this._html;
    return this.children.map(c => typeof c === 'string' ? c : c.textContent).join('');
  }
  set innerHTML(v) {
    this._html = String(v);
    this.children = [];
    for (const m of this._html.matchAll(/\bid=(?:"([^"]+)"|'([^']+)'|([^\s>]+))/g)) {
      const id = m[1] || m[2] || m[3];
      if (!byId.has(id)) byId.set(id, new El('div', id));
    }
  }
  get innerHTML() { return this._html || this.children.map(c => typeof c === 'string' ? c : c.outerHTML()).join(''); }
  outerHTML() { return `<${this.tagName.toLowerCase()} class="${this.className}">${this.innerHTML || this._text}</${this.tagName.toLowerCase()}>`; }
  append(...items) {
    for (const it of items) {
      this.children.push(it);
      if (it && typeof it === 'object' && it.id) byId.set(it.id, it);
    }
  }
  replaceChildren(...items) { this.children = []; this.append(...items); }
  addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); }
  querySelector(sel) {
    if (sel.startsWith('#')) return byId.get(sel.slice(1)) || null;
    if (sel === 'input') return new El('input');
    return null;
  }
  querySelectorAll() { return []; }
  select() {}
}

const byId = new Map();
for (const id of ['data', 'rmhost', 'rmbar', 'bfhost', 'bfbar', 'wi', 'chg', 'exp', 'expt', 'expclose', 'expcopy']) {
  byId.set(id, new El('div', id));
}
byId.get('data').textContent = JSON.stringify(payload.data);

const storage = new Map(Object.entries(payload.storage || {}));
const localStorage = {
  getItem: k => storage.has(k) ? storage.get(k) : null,
  setItem: (k, v) => storage.set(k, String(v)),
};

const document = {
  body: new El('body'),
  getElementById: id => byId.get(id) || null,
  querySelector: sel => {
    if (sel.startsWith('#')) return byId.get(sel.slice(1)) || null;
    return null;
  },
  querySelectorAll: () => [],
  createElement: tag => new El(tag),
  addEventListener: () => {},
  execCommand: () => {},
};

const windowObj = {
  location: { hash: payload.hash || '' },
  addEventListener: () => {},
  print: () => {},
};

const sandbox = {
  window: windowObj,
  document,
  localStorage,
  location: windowObj.location,
  history: { replaceState: () => {} },
  navigator: {},
  URLSearchParams,
  Date,
  Math,
  JSON,
  Set,
  Map,
  Object,
  Array,
  String,
  Number,
  Boolean,
  console,
};
sandbox.globalThis = sandbox;
vm.runInNewContext(payload.js, sandbox);

// Collect rendered pills, roadmap rows, changes bar, and brief markdown.
const rmbar = byId.get('rmbar');
const pills = [];
for (const c of rmbar.children) {
  if (c && c.className === 'cnt') {
    for (const p of c.children) pills.push({ cls: p.className, text: p.textContent });
  }
}
const rmhost = byId.get('rmhost');
const grid = rmhost.children[0];
const rows = grid ? grid.children.filter(c => c.dataset && c.dataset.k).map(c => ({ key: c.dataset.k, html: c.innerHTML })) : [];
const result = {
  pills,
  rows,
  chgDisplay: byId.get('chg').style.display,
  chgHtml: byId.get('chg').innerHTML,
  bfHtml: byId.get('bfhost').innerHTML,
  bfMd: windowObj.__bfmd || '',
};
process.stdout.write(JSON.stringify(result));
"""


def sample_data():
    return {
        "base": "https://jira.example.com",
        "project": "PROJ",
        "facets": {
            "cons": [{"k": "APP", "name": "Consumer App"}],
            "prov": [{"k": "SEC", "name": "Security"}],
        },
        "alledges": [
            ["PROJ-1", "PROJ-2"],
            ["SEC-1", "PROJ-3"],
            ["PROJ-2", "APP-1"],
        ],
        "issues": {
            # Committed: has owner, parent, dates, due date, Ready, no blockers
            "PROJ-1": {
                "key": "PROJ-1", "sum": "Foundation", "st": "Implementing", "who": "Ana", "par": "INIT-1",
                "parsum": "Initiative One", "pardue": "2026-12-01", "start": "2026-01-01", "end": "2026-03-01",
                "due": "2026-03-15", "refine": "Ready", "flagged": False, "core": True, "ext": False,
                "url": "https://jira.example.com/browse/PROJ-1",
                "blocks": [{"k": "PROJ-2", "st": "Backlog", "s": "Dependent", "ext": False}],
                "blockedBy": [],
            },
            # At risk: planned to start 2026-02-01 before PROJ-1 ends 2026-03-01 -> forecast slips past plan & APP-1 due
            "PROJ-2": {
                "key": "PROJ-2", "sum": "Dependent", "st": "Backlog", "who": "Ben", "par": "INIT-1",
                "parsum": "Initiative One", "pardue": "2026-12-01", "start": "2026-02-01", "end": "2026-03-15",
                "due": None, "refine": "Refine", "flagged": False, "core": True, "ext": False,
                "url": "https://jira.example.com/browse/PROJ-2",
                "blocks": [{"k": "APP-1", "st": "Backlog", "s": "Adopt platform", "ext": True}],
                "blockedBy": [{"k": "PROJ-1", "st": "Implementing", "s": "Foundation", "ext": False}],
            },
            # At risk: blocked by SEC-1 which is still Backlog and has no due date
            "PROJ-3": {
                "key": "PROJ-3", "sum": "Needs security", "st": "Backlog", "who": "Chi", "par": "INIT-1",
                "parsum": "Initiative One", "pardue": "2026-12-01", "start": "2026-04-01", "end": "2026-05-01",
                "due": None, "refine": "Refine", "flagged": False, "core": True, "ext": False,
                "url": "https://jira.example.com/browse/PROJ-3",
                "blocks": [],
                "blockedBy": [{"k": "SEC-1", "st": "Backlog", "s": "Security review", "ext": True}],
            },
            # Unplanned: missing owner and dates
            "PROJ-4": {
                "key": "PROJ-4", "sum": "Unplanned item", "st": "Funnel", "who": "", "par": "",
                "parsum": "", "pardue": None, "start": None, "end": None,
                "due": None, "refine": "Evaluate", "flagged": False, "core": True, "ext": False,
                "url": "https://jira.example.com/browse/PROJ-4",
                "blocks": [],
                "blockedBy": [],
            },
            # Likely: has owner, parent, dates, no due date, no blockers
            "PROJ-5": {
                "key": "PROJ-5", "sum": "Steady work", "st": "Backlog", "who": "Dee", "par": "INIT-1",
                "parsum": "Initiative One", "pardue": "2026-12-01", "start": "2026-03-01", "end": "2026-04-01",
                "due": None, "refine": "Refine", "flagged": False, "core": True, "ext": False,
                "url": "https://jira.example.com/browse/PROJ-5",
                "blocks": [],
                "blockedBy": [],
            },
            "APP-1": {
                "key": "APP-1", "sum": "Adopt platform", "st": "Backlog", "due": "2026-03-20",
                "core": False, "ext": True, "blocks": [], "blockedBy": [],
            },
            "SEC-1": {
                "key": "SEC-1", "sum": "Security review", "st": "Backlog", "due": None,
                "core": False, "ext": True, "blocks": [], "blockedBy": [],
            },
        },
    }


def run_roadmap_js(data, storage=None, hash_str=""):
    payload = json.dumps({"js": roadmap.JS, "data": data, "storage": storage or {}, "hash": hash_str})
    r = subprocess.run([NODE, "-e", NODE_HARNESS], input=payload, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError(f"Node harness failed: {r.stderr}\n{r.stdout}")
    return json.loads(r.stdout)


class RoadmapAssets(unittest.TestCase):
    def test_markup_and_assets_present_and_embed_safe(self):
        for name, val in (("BRIEF", roadmap.BRIEF), ("PANEL", roadmap.PANEL), ("CSS", roadmap.CSS), ("JS", roadmap.JS)):
            self.assertIsInstance(val, str, name)
            self.assertTrue(val.strip(), name)
            self.assertNotIn("</script", val.lower(), name)
        for token in ("id=rm", "id=rmbar", "id=rmhost", "id=wi", "id=chg", "id=exp"):
            self.assertIn(token, roadmap.PANEL)
        for token in ("id=bf", "id=bfbar", "id=bfhost"):
            self.assertIn(token, roadmap.BRIEF)

    @unittest.skipIf(not NODE, "node not found")
    def test_js_passes_node_syntax_check(self):
        r = subprocess.run([NODE, "--check"], input=roadmap.JS, capture_output=True, text=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)


@unittest.skipIf(not NODE, "node not found")
class RoadmapBehavior(unittest.TestCase):
    def test_confidence_classification_and_blocker_forecast_slip(self):
        out = run_roadmap_js(sample_data())
        pills = {p["cls"]: p["text"] for p in out["pills"]}
        self.assertEqual(pills["pill c-committed"], "1 committed")
        self.assertEqual(pills["pill c-likely"], "1 likely")
        self.assertEqual(pills["pill c-risk"], "2 at risk")
        self.assertEqual(pills["pill c-unplanned"], "1 not yet planned")

        by_key = {r["key"]: r["html"] for r in out["rows"]}
        # PROJ-2 started before PROJ-1 ended -> ghost bar shown and forecast slips behind plan
        self.assertIn("class=ghost", by_key["PROJ-2"])
        self.assertIn("behind its plan", by_key["PROJ-2"])
        # PROJ-3 waits on external blocker SEC-1 with no date
        self.assertIn("another project with no date", by_key["PROJ-3"])
        # PROJ-4 lists missing planning fields
        self.assertIn("no owner", by_key["PROJ-4"])
        self.assertIn("no dates", by_key["PROJ-4"])

    def test_whatif_override_in_local_storage_surfaces_change_bar(self):
        key = "po-whatif:https://jira.example.com:PROJ"
        storage = {key: json.dumps({"PROJ-1": {"shift": 4}})}
        out = run_roadmap_js(sample_data(), storage=storage)
        self.assertEqual(out["chgDisplay"], "flex")
        self.assertIn("1 local change", out["chgHtml"])
        # Shifting PROJ-1 by +4 weeks pushes it past its commitment date 2026-03-15 -> now at risk
        pills = {p["cls"]: p["text"] for p in out["pills"]}
        self.assertEqual(pills["pill c-committed"], "0 committed")
        self.assertEqual(pills["pill c-risk"], "3 at risk")

    def test_stakeholder_brief_computes_late_gap_for_consumer(self):
        out = run_roadmap_js(sample_data(), hash_str="#for=APP")
        self.assertIn("What Consumer App can rely on from us", out["bfMd"])
        self.assertIn("APP-1", out["bfMd"])
        self.assertIn("late by", out["bfMd"])
        self.assertIn("g-late", out["bfHtml"])


if __name__ == "__main__":
    unittest.main()
