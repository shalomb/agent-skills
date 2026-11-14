# 0004. Markdown under /r/ is rendered by a static viewer page served by nginx

- Status: Accepted
- Date: 2026-11-14
- Context: handoff notes under `/r/handoffs/` were served as `text/plain` and read as raw Markdown

| Y-statement | |
| :-- | :-- |
| In the context of | reading Markdown notes (handoffs, run notes) in a browser through the report server |
| facing | nginx serving `*.md` as plain text, and no wish for a second process beside nginx |
| we decided for | rewriting `*.md` under `/r/` to a static `viewer.html` that fetches the file with `?raw=1` and renders it in the browser with vendored marked and DOMPurify |
| and neglected | a render sidecar behind `proxy_pass`; njs or Lua (module not installed); pre-rendering `.md.html` files |
| to achieve | a readable page with no new process, no new nginx module, and the allow list of ADR 0002 unchanged |
| accepting that | rendering needs JavaScript, and a second Markdown renderer sits next to the fixed Python one of ADR 0001 |
| because | ADR 0001 covers report bundles; ad-hoc notes have no bundle step, and the viewer sanitises its output |
| revisit when | notes need the same diagram and glossary handling as reports, or the look drifts from `report.css` |

## Rules

- `GET /r/**/*.md` answers with `viewer.html`; `?raw=1` answers with the file itself.
- A missing file is 404, never the viewer. Dot segments and symlinks follow ADR 0002.
- `/viewer/` serves the skill's `assets/` directory only. `/src/` is not rewritten.
- Output passes DOMPurify before it enters the page.
