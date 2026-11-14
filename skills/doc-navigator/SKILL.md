---
name: doc-navigator
description: Query, discover, inspect origin workspaces, and trace lineage of documents in the /doc library using the headless doc CLI tool.
---

# doc-navigator

`doc` is a headless, read-only CLI over the `/doc` library. It reads `index.json` and each document's `meta.json` and never changes the library. Use it to find a filed document, trace it to the workspace that produced it, and resume work from there.

Reference: `docs/how-to/doc-cli.md` in the dotfiles repo.

## When to use

- The user mentions a past document, report, decision record or deck ("the postgres decision doc", "last week's product-teams write-up").
- You need to resume editing a filed document or apply stakeholder feedback to it.
- You need the original Markdown, not the rendered HTML.
- You need to share a document as a self-contained bundle.

## Library root

`doc` uses the first of these that is set: `DOC_ROOT`, `LEAD_DOCS_ROOT`, then `$XDG_CACHE_HOME/agent-skills/docs` (default `~/.cache/agent-skills/docs`). If `index.json` is missing it prints an error and exits 1.

## Workflows

Always pass `--json` (or `--paths`) in agent workflows. Do not parse the aligned table.

### 1. Find by keyword or topic

```bash
doc find postgres --json | jq -r '.[] | [.id, .title] | @tsv'
```

`doc find <query...>`: all words must match title, summary, kind, repo, date or tags.

### 2. Filter by tag or kind

```bash
doc list --tag takos --kind decision --json
doc list --tag takos --paths          # one path per line
```

`doc list [--tag T] [--kind K]` returns newest first. Cards carry `id` and `abs_path`.

### 3. Find the origin workspace

```bash
doc origin <ref> --json               # repo, worktree, origin source path
doc origin <ref> --paths
```

Use this to `cd` into the worktree that produced the document.

### 4. Get the original Markdown

```bash
doc source <ref>                      # print source.md to stdout
doc source <ref> --open               # open in $VISUAL/$EDITOR (humans only)
```

Exits 1 if no `source.md` was stored. Agents should print, not `--open`.

### 5. Export a bundle

```bash
doc export <ref> --zip -o /tmp/share/<id>.zip
```

The zip holds `index.html`, `source.md` (if stored), `assets/` and `meta.json`. Old `versions/` are left out. `origin` in `meta.json` is reduced to a file name, so no private path leaves the machine. `doc` refuses to write inside a git tree (exit 2); pick an `-o` outside the repo. Default folder: `<DOC_ROOT>-exports/`.

## `<ref>` forms

Document id (directory name), `kind/id`, a unique id prefix, a unique substring of id or title, or a path to the document's `index.html` or directory.

## Resume editing or apply feedback

1. Locate: `doc find <topic> --json | jq -r '.[0].id'`. If several match, narrow with `--tag`/`--kind` before choosing.
2. Trace: `doc origin <id> --json`. Note the repo and worktree.
3. Read source: `doc source <id> > /tmp/<id>.md`. Edit this, or the origin file if it still exists in the worktree.
4. Apply the feedback (meeting notes, review comments) to the Markdown.
5. Re-file the result with the normal `/doc` generation flow from the origin worktree. Do not hand-edit files inside the library: `doc` is read-only by design.
6. Hand-off: `doc export <id> --zip -o <dir>` for a shareable bundle.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | success |
| 1 | no index, no matching document, or no `source.md` |
| 2 | ambiguous ref, `export` without `--zip`, or export target inside a git tree |

On exit 2 for an ambiguous ref, list candidates with `doc find <ref> --json` and retry with a full id.

## Guardrails

- Read-only: never write into `DOC_ROOT`.
- Prefer `--json`/`--paths` over table output.
- Do not paste absolute origin paths into shared artifacts; exports already strip them.
