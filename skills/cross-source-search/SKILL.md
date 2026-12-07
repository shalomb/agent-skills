---
name: cross-source-search
description: Find a thing quickly across the local disk, GitHub issues and PRs, and Jira, with indexes and server-side search, not a crawl. Use when you must locate an original file, request, policy, ticket or decision and you do not know where it lives. Triggers on "where is", "find the original", "search everywhere", "which issue had", "I gave them a file". Not for searching inside one known repo (use rg or git grep) or the public web (use native-web-search).
compatibility: Needs plocate (or locate), gh (authenticated) and jira-cli (ankitpokhrel). Python 3 standard library.
metadata:
  tier: utility
  utility: true
  supports: everyone
---

# Cross-source search

Find information across disk, GitHub and Jira in seconds. Use the indexes that each system already keeps. Do not crawl.

Who calls xsearch and why: [user stories and empathy maps](references/user-stories.md).

## Rules

1. **Index first, crawl last.** `plocate`, GitHub search and Jira JQL are indexed. A recursive `rg` over `~` is not indexed. Use `rg` only on a small tree that you already know.
2. **Fan out in parallel.** Ask all sources at the same time. One slow source must not block the others.
3. **Search for a distinctive string.** GitHub and Jira split terms on `-`, so `team-x` becomes `team` and `x` and gives noise. Put the term in quotes when you type `gh` or `jira` yourself (`xsearch.py` adds the quotes for you). Prefer an exact path fragment (`aws/sts/app-role`), a role or resource name, a ticket key or a change number.
4. **The name you remember can be wrong.** A file name in `~/Downloads` can come from a later export, not from the original. When the name gives no hit, search for a string from the content.
5. **Follow the links.** One good hit (an issue) often names the ticket, the PR and the person. Read that hit before you search again.

## Setup

GitHub and Jira have no built-in defaults. Set them once per shell, repo (`.envrc`) or call:

```bash
export XSEARCH_GITHUB_ORG=my-org            # or --org my-org
export XSEARCH_JIRA_PROJECTS=ABC,XYZ        # or --jira-projects ABC,XYZ
```

A source with no configuration is skipped with a note on stderr. Disk search needs no setup.

## Quick start

```bash
S=skills/cross-source-search/scripts
$S/xsearch.py "app-sts-policy"                    # disk + GitHub + Jira, about 2 s
$S/xsearch.py "payments-role" --sources github,jira
$S/xsearch.py "vault" --jira-projects ABC,XYZ --limit 10
```

Each hit has a source label: `[disk]`, `[github]`, `[jira:KEY]`. Errors, skipped tools and "no hits" go to stderr. The script does not stop when one source fails.

## The ladder

Go down one step only when the step above gives no answer.

| Step | Source | Command | Finds |
|---|---|---|---|
| 1 | Disk names | `plocate -i TERM` | File and folder names on all disks. Fast. It does not find contents. |
| 2 | GitHub issues and PRs | `gh api -X GET search/issues -f q='org:ORG "TERM"'` | Bodies and titles, org-wide, server side |
| 3 | Jira | `jira issue list -p KEY -q 'text ~ "TERM"' --order-by updated --plain` | Summary, description, comments |
| 4 | GitHub code | `gh api -X GET search/code -f q='org:ORG "TERM"'` | Default branch only. Much code is not indexed. |
| 5 | Local git history | `git -C REPO log --all -S'TERM' --oneline` | Strings that were removed. Use on a known repo only. |
| 6 | Local contents | `timeout 30 rg -l -i TERM DIR` | One known folder, never `~` |

Notes:

- `jira -q` adds `project = KEY AND (...)` to the JQL. Do not put `ORDER BY` in `-q`. Use `--order-by`.
- `gh search issues` drops some qualifiers and quotes. `gh api search/issues` sends the query as written.
- The locate database is updated each day. Files from today can be missing. Run `ls -lt ~/Downloads | head` for recent files.
- Issue bodies hide content in `<details>` blocks. Search the issue JSON (`gh issue view N --json body,comments`), not the rendered page.

## Disk zones and fallback

`xsearch.py` searches disk in zones. A hit from a nearer zone ranks first.

| Zone | Where | Names tool | Contents tool |
|---|---|---|---|
| 0 | Current git repo, or current folder | `git ls-files`, then `fd`, then `find` | In a repo: `git grep`, then `rg`, then `grep -r` |
| 1 | Parent of the repo | `fd` | None |
| 2 | `~/Downloads`, `~/Desktop`, `~/Documents`, `/tmp` | `fd` (depth 2) | None |
| 3 | All disks | `plocate` | None |

Each step is the fallback for the step before it. A missing tool never stops the run. The script prints each fallback on stderr, for example `zone 0: git ls-files missing, using fd`. `find` always has a depth limit and the zone time limit. It runs in zone 0 only, so it never walks the home folder. Zones 1 and 2 then rely on `plocate`.

Options:

- `--under DIR`: search only `DIR` with one live tool. `plocate` does not run.
- `--all`: turn off ignore rules (`fd -I`, `git ls-files` without `--exclude-standard`). Use it when the ignored-files hint appears.

## Broad term hint

If zone 3 reaches its cap, or more than 80 percent of its hits are noise, the script prints a hint on stderr. The hint names the three folders with most hits. Then do one of these:

1. Add a path fragment or an extension.
2. Use a string from the content.
3. Use `--under DIR`.

## Example

The request was: "find the originals of the `team-x-{dev,tst,prd}-policy` files that I gave another team".

1. `plocate -i team-x` gave only the new `~/Downloads` exports.
2. `team-x` gave noise on GitHub. A string from the file content, `app-sts`, found an issue.
3. The issue has the originals as `app-sts-{dev,tst,prd}.hcl` in `<details>` blocks. The policy names in use came later.

## Gotchas

- Wikis, chat and e-mail are not in scope. Use them for leads only.
- Jira gives the same answer for an empty result and an unknown project. Check the project key if you expect hits.
- Type `--` before a term that starts with `-`: `xsearch.py -- "-x"`.
- The script searches file contents only inside the current git repo (zone 0). It does not search contents elsewhere (rule 1).
