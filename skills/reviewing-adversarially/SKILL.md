---
name: reviewing-adversarially
description: >
  Adversarially review code, diffs, branches, or GitHub pull requests by trying
  to break the change against software design principles, caller impact, and
  real failure modes. Use when reviewing code, a diff, a PR, or checking for
  bugs, edge cases, security holes, structural decay, weak tests, or scope
  drift. Not for whole-suite quantitative test audits (use farley-tdd),
  authoring or auditing Gherkin BDD specs (use adzic-bdd), falsifying a single
  disputed claim (use prove), proposing broad codebase refactors (use
  improve-codebase-architecture), checking branch or CI hygiene (use
  checking branch/CI hygiene or merging and landing work (use landing).
compatibility: Requires git; GitHub PR reviews require authenticated gh CLI.
metadata:
  version: 2.0.0
---

# Reviewing Adversarially

Try to break the change. Find what fails in reality, erodes module boundaries,
or drifts from declared scope—backed by concrete cases, never style taste.

- **Reviewer only:** never edit source files.
- **Never auto-merge:** reviewing and landing are separate jobs. Only merge if
  the caller explicitly delegates merge authority; otherwise hand off to `landing`.
- **Repo-local standards win:** before applying generic criteria, check whether
  the target repository defines its own review agents or repo-local review
  skills:

```bash
{SKILLS_DIR}/_common/scripts/find-repo-agents.sh review
```

If any files are returned, read them and merge their rules into your review,
letting the repo's rules take precedence on conflict. Also check `docs/adr/`
and `GLOSSARY.md` when present.

## Workflow

Copy this checklist for non-trivial reviews:

```
- [ ] 1. Establish scope, declared load, and repo standards
- [ ] 2. Read beyond the diff (callers, hubs, real test output)
- [ ] 3. Pass 1 — Attack the change through lifecycle and design lenses
- [ ] 4. Pass 2 — Falsify your own candidate findings against the code
- [ ] 5. Deliver verdict (and post PR review when reviewing a PR)
```

### 1. Establish scope, declared load, and repo standards

- **Standalone (diff, branch, commits, or files):** identify the ticket, spec,
  or commit intent, and the declared load (from spec, README, or deploy config;
  if undeclared, state the load you assume).
- **GitHub PR (URL or number):** gather PR metadata, linked issues, and CI
  status first:

```bash
uv run {SKILLS_DIR}/reviewing-adversarially/scripts/pr_context.py <pr-url-or-owner/repo#N>
```

Inspect the file list first (`git diff --stat <base-ref>...HEAD`, using
`base_ref` from `pr_context.py` or the repo's default branch, or `changed_files`
from `pr_context.py`) before reading raw diffs. Check `truncated` in
`pr_context.py` output—if any list was truncated, fetch the remainder or record
it under `## Not checked`. Skip generated files and lockfiles, and read in risk
order: **trust/public boundaries → state transitions & migrations → callers →
tests → mechanical renames**. Then read the targeted hunks with
`git diff <base-ref>...HEAD -- <paths>` or `gh pr diff <N>`.

### 2. Read beyond the diff

Do not review a diff in isolation:

- **Callers and callees:** read every caller of a changed function or interface
  to verify contract compatibility and blast radius.
- **Structural context (when installed):** if a touched file looks oversized or
  heavily imported, check fan-in and churn (`codemap --importers <file>` or
  `uv run {SKILLS_DIR}/git-forensics/scripts/forensics.py report`) to see if the
  diff is appending to a hotspot.
- **Verification:** run the repository's real test command (`Makefile`,
  `justfile`, `pytest`, `go test`, etc.) and capture actual output. Never claim
  a failure is pre-existing without verifying it fails on the base ref or is
  provably unreachable from the diff.

### 3. Pass 1 — Attack the change

Treat the PR description, commit messages, and comments as unverified claims.
Apply the catalogue principles in
[references/lifecycle-principles.md](references/lifecycle-principles.md) on every
review.

Read [references/design-lenses.md](references/design-lenses.md) when evaluating
module boundaries, seams, trust/error/resource boundaries, domain terminology,
compatibility, or common AI-authored failure modes.

Read [references/test-review-lens.md](references/test-review-lens.md) whenever
the diff adds or modifies tests, or changes production behaviour that requires
tests—sharpen weak, mocked-away, flaky, or implementation-coupled tests with
concrete fixes.

Generate concrete candidate failure hypotheses rather than ticking a flat
checklist—focus your energy on the diff's real risk surface.

### 4. Pass 2 — Falsify your own candidate findings

Before reporting anything, try to **disprove** every candidate finding against
the actual codebase:

- **Verify reachability:** confirm the caller exists, the bad input or `None`
  is not already rejected at an upstream boundary, and the failure path is
  actually reachable under the declared load.
- **Drop unverified worries:** if you cannot trace a concrete input/state to a
  wrong result (*Evidence-First*), delete the finding. Never invent minor
  complaints to look thorough—a clean `APPROVED` with zero findings is a valid
  outcome.
- **Respect marked shortcuts:** a shortcut marked in code with its limit and
  upgrade trigger is a decision, not a finding, unless declared load crosses
  that limit.
- **Pair every `CRITICAL` with a fix:** critique the code, not the author, and
  give a minimal concrete fix.

### 5. Deliver the verdict

Use one consistent verdict format:

```markdown
VERDICT: APPROVED | CHANGES_REQUESTED

## Summary
One short paragraph: what was reviewed, overall soundness, and key finding.

## Findings

| Severity | Location | Finding (concrete case) | Suggested fix |
| --- | --- | --- | --- |
| CRITICAL | `path/file.py:42` | ... | ... |
| MINOR | `path/file.py:87` | ... | ... |

## Verification
Commands run and relevant output lines.

## Not checked
What mattered but could not be read or run, or "none".
```

**Severity bar:**
- `CRITICAL` — breaches the *Never-Cut Floor* (correctness bug, security or
  least-privilege hole, swallowed write error, data loss, dropped requirement,
  scale failure at declared load, a test that would still pass if the fix were
  reverted, or a test that introduces non-determinism/flakiness). Blocks merge.
- `MINOR` — lean finding (dead code, speculative indirection, unmarked
  duplication), clarity/legibility issue, shallow-module seam smell, or missing
  non-critical edge-case test. Does not block merge.

**Posting to a GitHub PR:** use `scripts/post_pr_review.py` to submit the
summary and inline comments in a single native GitHub API call (no third-party
`gh` extension required). Preview with `--dry-run` first when unsure:

```bash
uv run {SKILLS_DIR}/reviewing-adversarially/scripts/post_pr_review.py \
  <pr-url-or-owner/repo#N> \
  --event COMMENT \
  --commit-id <head_sha> \
  --body-file /path/to/verdict.md \
  --comments-file /path/to/inline-comments.json
```

Passing `--commit-id <head_sha>` (from `pr_context.py`) anchors inline comments
to the exact commit reviewed if new commits land mid-review. Use
`--event REQUEST_CHANGES` for `CHANGES_REQUESTED`, `--event APPROVE` for
`APPROVED` (only when you are not the PR author—GitHub rejects self-approval;
use `COMMENT` instead).

## Follow-up reviews

When re-reviewing a branch or PR after fixes:

1. Check every prior `CRITICAL` finding (and any `unresolved_threads` from
   `pr_context.py`) to confirm the root issue was fixed rather than masked.
2. Inspect the incremental diff since the last reviewed commit
   (`git diff <last-sha>..HEAD`) for regressions introduced by the fix.
3. Re-run tests and check CI status (`failed_status_checks` and
   `failed_ci_runs`).
4. Do not move the goalposts by introducing new minor nits on untouched lines.

## Gotchas

- **GitHub rejects inline comments outside the diff hunk (`422`).** Only attach
  inline comments to changed lines present in the PR diff; put cross-file,
  caller-side, or whole-PR findings in the review summary body.
- **GitHub rejects `APPROVE` / `REQUEST_CHANGES` on your own PR.** Fall back to
  `--event COMMENT` when the authenticated `gh` user is the PR author.
- **Never reward golfed code under *Smallest Complete Change*.** Dense
  one-liners and nested ternaries fail *Clarity Over Brevity*.
- **Do not run `gh pr merge` from this skill.** Leave the PR open with the
  review posted; merging belongs to `landing` or the user.
- **Do not trust unverified "pre-existing failure" claims.** Check base ref or
  trace reachability before excluding a failing test.
- **Do not invent findings to look thorough.** If Pass 2 falsifies every
  candidate hypothesis, return `VERDICT: APPROVED` with zero findings.

## Scripts

Run with `uv run` (PEP 723, stdlib only). Run them; do not read them.

| Script | Purpose | Exit codes |
| --- | --- | --- |
| `scripts/pr_context.py` | Parse PR URL/`owner/repo#N`, fetch PR metadata, linked issues, Jira keys, and CI failures as JSON | `0` ok, `1` GitHub error, `2` bad args |
| `scripts/post_pr_review.py` | Post a PR review with optional inline diff comments via native `gh api` (`--dry-run` supported) | `0` ok, `1` GitHub error, `2` bad input |

Tests: `uv run --with pytest --with pytest-bdd pytest -q skills/reviewing-adversarially/tests`.

## Related skills

- `software-design-principles` — full catalogue behind `references/lifecycle-principles.md`
- `codebase-design` — deep-module and seam vocabulary
- `farley-tdd` — whole-suite quantitative test health audit (Farley Index)
- `adzic-bdd` — authoring and auditing Gherkin `.feature` specifications
- `prove` — Popperian falsification for high-stakes or disputed claims
- `improve-codebase-architecture` — broad structural refactor proposals
- `landing` — branch hygiene (`/doctor`), history tidy (`smart-squash`), `/polish`, and `/land`
- `landing` — polishing, merging, and cleaning up branches
- `receiving-code-review` — processing review feedback with technical rigor
