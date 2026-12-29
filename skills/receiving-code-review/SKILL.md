---
name: receiving-code-review
description: >
  Evaluate and act on code review feedback with technical verification instead
  of blind compliance or performative agreement. Use when receiving PR comments
  or code review feedback before implementing changes, especially when feedback
  is unclear, conflicts with existing constraints, or looks technically
  questionable. Not for reviewing others' code or PRs (use
  reviewing-adversarially) or merging and cleaning up branches (use landing).
metadata:
  version: 2.0.0
---

# Receiving Code Review

Verify before implementing. Ask before assuming. Technical correctness beats
social performance.

## Workflow

1. **Read** all feedback items completely before editing anything.
2. **Clarify** any unclear or ambiguous items *first*—do not implement a partial
   subset while leaving related items unresolved.
3. **Verify** every technical claim against the actual codebase (callers,
   compatibility targets, tests, ADRs) before accepting it.
4. **Evaluate** whether the suggestion is sound and necessary for *this*
   codebase (run a YAGNI check with `rg` or LSP before adding new abstractions
   or endpoints).
5. **Respond** with a factual technical acknowledgment or reasoned pushback.
6. **Implement** in priority order—**blocking issues (bugs, security) → simple
   fixes → complex refactors**—running tests after each fix.

## Verification & Pushback

Before implementing feedback from an external reviewer (human or automated):

- Check whether the suggestion breaks existing callers, platform/version
  targets, or prior architectural decisions (`docs/adr/`).
- Check for YAGNI: if a reviewer asks to "implement properly" a feature or
  endpoint, search the codebase (`rg` / LSP) for actual callers first. If
  unused, ask whether to remove it instead.
- If a technical claim is disputed or non-obvious, verify it with `prove`
  rather than arguing from intuition.
- If you cannot verify a claim without missing context, state what you cannot
  verify and ask how to proceed.

Push back with concrete evidence (code paths, test output, compatibility
constraints)—never defensiveness. If your pushback turns out to be wrong, state
the correction factually (`"Checked X—it does Y. Fixing now."`) and move on.

## Tone: Agent Chat vs. GitHub PR Threads

Keep the two channels distinct:

- **In agent-to-user chat:** skip performative flattery (`"You're absolutely
  right!"`, `"Great point!"`, `"Thanks for catching that!"`). Restate the
  technical requirement, push back with evidence, or state the fix directly
  (`"Fixed in src/auth.py:42 — added null check before token parse."`).
- **On GitHub PR threads with human reviewers:** stay concise and factual, but
  do not be artificially terse or abrasive—a brief collegial acknowledgment
  alongside the technical summary and commit SHA is appropriate.

Reply inline in the comment thread rather than posting a disconnected top-level
PR comment:

```bash
gh api "repos/{owner}/{repo}/pulls/{pr}/comments/{comment_id}/replies" \
  -f body="Fixed in <sha> — <brief technical summary>."
```

## Gotchas

- **`gh api .../comments/{comment_id}/replies` requires the inline comment
  database ID, not the review ID or GraphQL thread node ID.** Passing the wrong
  ID fails with `404`.
- **Do not batch unrelated review fixes without testing each.** A later fix can
  mask or break an earlier one; verify incrementally and run
  `verification-before-completion` before reporting all items resolved.
- **Do not implement items 1, 2, 3 while items 4–5 are still unclear.** Related
  comments often share a design constraint; clarify first to avoid rework.
- **Do not apply anti-sycophancy chat rules blindly to public PR threads.**
  Eliminate empty flattery without sounding hostile to human teammates.

## Related skills

- `reviewing-adversarially` — performing a code, diff, or PR review
- `prove` — falsifying a disputed technical claim with concrete evidence
- `verification-before-completion` — confirming all tests pass before reporting done
- `landing` — polishing, merging, and cleaning up the branch once approved
