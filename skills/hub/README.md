# idun artefact hub

A landing page at `http://<host>/` that finds every artefact the agent skills
write to the shadow root (`~/.cache/agent-skills/`): /understand reports, /doc
documents, hand-offs, published folders (/r/po/), /teach topics.

## Use

- Type to filter cards as you type. Words match title, summary, repo, worktree,
  tags and key-values. No full-text search inside documents (out of scope).
- Filters: `tag:x` `repo:x` `wt:x` `src:x` `key:value` `after:YYYY-MM-DD`
  `before:YYYY-MM-DD`. Quote values with spaces: `repo:"my repo"`.
- Every tag, key-value, repo, worktree, date and source on a card is a link
  that adds that filter.
- `✎ tags` and `✎ keys` edit in place, with suggestions from all cards.
  An empty value removes a key. `/` focuses search; `Esc` clears it.
- The query lives in the URL (`http://idun/#tag:takos`), so views can be
  bookmarked and shared.

## Parts

| Part | Where | Notes |
|---|---|---|
| Page | `web/index.html`, copied to `~/.cache/agent-skills/hub/` | served at `/` by an internal rewrite to `/r/hub/index.html` |
| API | `hub/server.py`, systemd user unit `agent-skills-hub.service` | 127.0.0.1:8790; nginx proxies `/api/` |
| Cards | `hub/cards.py` | one adapter per source; a broken source or file is skipped with a warning |
| Edits | `hub/store.py` -> `~/.local/state/agent-skills/hub/overlay.json` | tags replace, kv merge; artefacts are never changed |
| nginx | `/etc/nginx/agent-skills.d/hub.conf` | user-owned include of the ADR 0007 server; same allow-list |

API: `GET /api/cards`, `GET /api/vocabulary`, `PATCH /api/cards/<id>`
`{"tags": [...], "kv": {...}}`. Writes from a foreign `Origin` get 403.
Cards are rebuilt from disk at most every 5 s.

## Add a source

Write a generator `def name(root)` in `hub/cards.py` that yields `card(...)`,
add it to `ADAPTERS`, and add a test in `tests/test_cards.py`. Prefer reading a
catalogue file the producer already writes (as /understand and /doc do) over
scanning content.

## Cards

The page groups editions of one document (same title, ignoring case, and same
repo) under the newest, with an "N editions" toggle listing all of them. The
badge shows `kv.kind`, else the source name. The date carries a plain-words
age, plus "stale" past 60 days. Repo, worktree and key-values sit behind each
card's "details". The "N of M" counter counts artefacts, not groups.

## Dossiers

A dossier is a card you make from other cards: a title, plain-text notes, its own tags and a list of
documents. A document can sit in any number of dossiers, and is never changed by being in one.

- **Select:** long-press a card (touch, or hold the mouse button), or tick the box that shows on hover and
  focus, or shift-click. A bar at the bottom offers **New dossier**, **Add to…** and **Cancel**. `Esc` cancels.
  Selecting a card that shows "3 editions" takes all three.
- **Tags:** a dossier shows its own tags first, then the tags of its documents, dimmed. Change a document's
  tags and the dossier follows. Only the dossier's own tags are editable on the dossier.
- **Open one:** click the title or "N documents". The dossier gets its own page (`#dossier/<id>`): title,
  notes in full, tags (own, then dimmed ones from its documents), and the documents in the order you set,
  each with a one-line note. **← All documents** returns to the search you came from.
- **Edit there:** `✎ title`, `✎ notes`, `✎ tags`, per-document `✎ note`, `↑` `↓` to reorder, `− remove`, and
  **Delete dossier** (asks twice; the documents stay).
- **From a document:** a card in a dossier says "in <dossier>" and links to it. `in:<id>` still works as a search.
- Stored in `dossiers.json` beside `overlay.json` (`~/.local/state/agent-skills/hub/`).
  API: `POST /api/dossiers`, `PATCH` and `DELETE /api/dossiers/<id>`. A dossier cannot hold a dossier.

## Install

```bash
./install.sh --dry-run   # show every step
./install.sh             # copy the page, write the unit and snippet, reload nginx
./install.sh --uninstall
```

Needs the system nginx from `skills/understand/server/install-system.sh`.
No password: it uses the existing `nginx -t` and `systemctl reload nginx`
sudo rule. Install from the final checkout: the unit holds this path.

## Tests

```bash
python3 -m unittest discover -s skills/hub/tests
```
