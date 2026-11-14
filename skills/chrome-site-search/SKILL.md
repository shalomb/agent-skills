---
name: chrome-site-search
description: "Create, update and remove Chrome site-search shortcuts (address-bar keywords such as `jira foo`) from YAML, with Jira keywords that understand sub-arguments like `proj label foo`. Drives the user's running Chrome through its own settings page, so changes sync and persist. Use when the user wants to add, change, tune or list Chrome smart/keyword searches, build a Jira JQL shortcut, or widen/narrow what a keyword searches."
---

# chrome-site-search

Manage Chrome's site-search keywords from config files instead of clicking through
`chrome://settings/searchEngines`. Run `scripts/chrome-site-search` (stdlib-light Python via `uv`).

## One-time setup

Chrome must expose DevTools for your real profile: open `chrome://inspect/#remote-debugging`
and enable it. Each new connection may show an **Allow** prompt in Chrome. If the script
reports it timed out, ask the user to look for that prompt, then retry.

## Commands

```bash
chrome-site-search list              # live keywords in Chrome
chrome-site-search diff [KW ...]     # declared vs live, and whether the page is stale
chrome-site-search apply [KW ...]    # add/update keywords and write the redirect page
chrome-site-search render            # rewrite the redirect page only; no Chrome connection
chrome-site-search explain "pj label foo bar"   # the JQL that typing it would open (needs node)
chrome-site-search import            # preview Chrome keywords not yet in your config (writes nothing)
chrome-site-search import KW ...     # bring named keywords under config (--all for every one)
chrome-site-search remove KW ...     # delete keywords from Chrome
chrome-site-search show-config       # merged config, with each entry's source file
```

Always `diff` before `apply`. `apply` only adds or updates keywords that are declared;
it never deletes anything else.

## Config layers (later wins, per keyword)

1. `keywords.yaml` in this skill: public, generic defaults only.
2. `~/.config/chrome-site-search/keywords.yaml`: private overlay (company hosts, projects).
3. `~/.config/chrome-site-search/keywords.d/*.yaml`: one file per project, in name order.

**Never put organisation-specific hosts, projects or names in this skill directory.**
Set `enabled: false` on a keyword to opt out of a public default.

```yaml
defaults:
  jira:
    site: https://jira.example.com
    where: project = PROJ AND issuetype = Epic
    status_not: [Closed, Cancelled]
    order: created DESC

keywords:
  pj:
    name: PROJ epics
    jira: { search: [summary] }      # the default search for `pj foo`
  gh:
    name: GitHub
    url: "https://github.com/search?q=%s"
```

Plain entries use `url:` with `%s` where the typed text goes.

## Jira keywords and the redirect page

A Jira entry written with `search:` does not put JQL in Chrome. Chrome opens a local page,
`~/.local/share/chrome-site-search/go.html`, which reads what was typed after the keyword
and builds the JQL. `render` writes three files there, outside the repo:

| File | Contents | Source |
|---|---|---|
| `go.html` | a small shell that loads the other two | `templates/go.html` (public) |
| `engine.js` | the logic: tokenising, folding words into clauses, modes | `templates/engine.js` (public) |
| `config.js` | data only: fields, scope and modes per keyword | generated from your YAML (private) |

The data folder is a copy, not a link into the repo, so switching branches or a half-edited
template never changes live address-bar behaviour until you `render`. Changing the config
only needs `render`; Chrome is not involved. Chrome registration (`apply`) is needed only to
add, rename or remove a keyword.

`engine.js` must stay a **classic script** with no `fetch()` and no ES modules: Chrome blocks
both on `file://` pages (tested on Chrome 157; a classic `<script src>` to a sibling file
works, including with a query string in the URL).

| Typed | Result |
|---|---|
| `pj foo` | the entry's default `search` |
| `pj foo bar` | foo **or** bar: `(summary ~ "foo" OR summary ~ "bar")` |
| `pj "foo bar"` | the exact phrase |
| `pj label foo bar` | `(labels in ("foo", "bar"))`; a label cannot contain a space |
| `pj comp data quality` | `(component in ("data quality", "data", "quality"))`: the whole text and each word, since names can contain spaces |
| `pj name foo` / `pj text foo` / `pj desc foo` | summary / text / description |
| `pj all foo` | text, labels and components |
| `pj any foo` | the same, closed statuses included |
| `pj 123` or `pj PROJ-123` | open that issue |
| `pj` or `pj ?` | show the grammar |

A mode word counts only when something follows it, so a lone `label` is searched for as text.
Append `&dry` to the page URL to see the JQL it would open instead of going to Jira.

Override or add modes per entry with `jira.modes`; a mode set to `null` is dropped. An entry
with hand-written `jql:` skips the page and puts the JQL straight into Chrome, with `%s`
where the typed text goes.

## Design principle: extend outwards

The user types a few words, gets a shortlist, then wants to widen it **in Jira's own
editor**. The generated JQL is shaped for that:

```
(summary ~ "agent") AND project = PROJ AND issuetype = Epic AND status NOT IN (Closed, Cancelled) ORDER BY created DESC
(labels in ("agent-skills")) AND project = PROJ AND ...
```

- **The tweakable part comes first**, in its own parenthesised group, even for one clause.
  It stands out, and the typed text never touches the structural clauses after it.
- **Spaces separate alternatives; quotes group a phrase.** Several words fold into `OR`
  clauses (or one `in (...)` list) inside that group. The scope is already narrow (one
  project, one issue type, closed statuses hidden), so favour recall: a misremembered word
  should cost a few extra rows, never an empty result. Mind the trade-off: results are
  ordered by the configured `order`, not by how many words matched.
- **Parentheses make editing safe.** Adding `OR component in ("x")` inside the group cannot
  change how the `AND` filters (project, type, status) apply, and the user does not need to
  remember JQL's precedence rules.
- **Prefer `in (...)` where the field allows it** (`labels`, `component`): widening is one
  more value in the same list. Text fields (`summary`, `text`) widen with `OR`.
- **The scope is shared config**, not retyped per keyword: set `where`, `status_not` and
  `order` once under `defaults.jira`.

Know the Jira particulars so the user does not have to: `text ~` searches summary, description
and comments but **not** labels or components; labels and components match exact values only.

## Importing the keywords you already have

`import` reads the keywords you created in Chrome (never the built-in `@history`-style ones,
and nothing already in your config) and writes them to
`~/.config/chrome-site-search/keywords.d/imported.yaml`.

- **Everything imports as private.** `import` never writes into this skill directory. Most
  personal shortcuts name internal hosts, projects or orgs, and this skill may live in a public repo.
- **The preview is read-only.** With no arguments it lists candidates and marks each
  `private` or `could be public`. `could be public` is only a hint: a public host, a shallow
  path, no `org:`/`user:`/`repo:`/`site:` scoping, and no match for the organisation in your
  Jira `site` or for the patterns in `~/.config/agent-skills/pii-patterns-local` (`label|regex`
  lines). Anything uncertain is `private`.
- **Sharing one is a deliberate copy.** Move an entry from `imported.yaml` into this skill's
  `keywords.yaml` only after reading it; a company host or org name must never go there. If the
  repo has a PII pre-commit hook, put your organisation's names in that local patterns file so
  it can catch a slip.
- A keyword whose URL has no `%s` is a fixed-page shortcut and is kept as it is.

## Iterating on levels without Chrome

Tuning what each level searches is a YAML-and-terminal loop: edit the config, `render`, then
`explain "pj label foo bar"` to see the exact JQL. `explain` runs the page's own `engine.js`
under node, so what it prints is what the address bar would open. Run the engine tests with
`node --test tests/engine.test.js` from this directory. The config, import and classification
logic is covered by `uv run --with pytest --with pyyaml --with websockets pytest tests/test_script.py`.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "Remote debugging is off" | Enable it at `chrome://inspect/#remote-debugging` |
| "did not accept the connection within 45s" | Approve the Allow prompt in Chrome, or re-toggle the setting, then retry |
| Edit does not stick | Never edit Chrome's `Web Data` database directly: each row carries a hash and Chrome syncs the old value back. Use this tool. |
| Keyword opens a blank/old page | `chrome-site-search render`, then `diff` |
