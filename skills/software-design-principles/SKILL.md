---
name: software-design-principles
description: >
  Capture, catalogue, retrieve, and extract software design principles and
  engineering lessons from coding sessions or git history. Use when the user
  asks to "capture a design principle", "remember this principle", "what
  principles do we have", "apply our design principles", "what is the lesson
  here?", "reflect on this code", or wants engineering takeaways from recent
  commits or diffs. Not for session retrospectives that improve agent tooling
  or skills (use retro).
---

# Software Design Principles

Capture, retrieve, and extract grounded software design principles from real
code changes and sessions.

## Workflows

### 1. Capturing a New Principle
When the user asks to capture or remember a newly discovered design principle:
1. Identify the core concept, context, and the problem it solves.
2. Read the existing catalogue in [references/index.md](references/index.md) to ensure no duplicates.
3. State the problem and solution in **domain-agnostic** terms — no specific
   language, framework, or vendor. The concrete discovery context belongs in
   the Example, not in the statement of the principle.
4. Identify **Tags** (e.g. UX, Architecture, Refactoring, Security) and any
   **Related Principles** already in the catalogue, for cross-referencing.
5. Create a new markdown file in `references/principles/<kebab-case-name>.md` with:
   - **Tags**, **Related Principles**, and (when applicable) **Related Augmented Coding Patterns** (immediately under the title)
   - **Context/Problem**
   - **Solution/Pattern**
   - **Example** (Use the exact coding context where it was discovered)
6. Append a link and a one-sentence summary to [references/index.md](references/index.md).
7. Confirm with the user that the principle has been saved and summarize it briefly.

### 2. Retrieving and Applying Principles
When you are about to make an architectural decision, or the user asks what principles we have:
1. Read [references/index.md](references/index.md) to load the current registry into your context.
2. If a principle seems relevant, read its specific `references/principles/<name>.md` file.
3. Follow **Related Principles** links — principles that cross-reference each
   other usually apply together.
4. Suggest the relevant principle(s) based on the user's current task and apply them directly to the code.

### 3. Extracting Lessons from Recent Git Changes
When the user asks what can be learned from recent commits, a branch, or a diff:
1. Read [references/se-principles.md](references/se-principles.md) first (and [references/anti-patterns.md](references/anti-patterns.md) when looking for improvement areas).
2. Determine scope (default: `git log main..HEAD --oneline` + `git diff main...HEAD` on a feature branch, or last 5 commits on `main`; use `git show <sha>` or `git diff` if specified). Read commit messages for intent; for diffs `> 500` lines, start with `git diff --stat` and read the top 3–5 files.
3. Identify the **1–2 dominant patterns** (structural decisions, trade-offs, before/after improvements, missed opportunities) grounded in specific files and lines.
4. Present each lesson reflectively (never lecturing): **What happened in the code** → **The principle at work** → **Why it matters** → **Takeaway for next time**. If changes are trivial housekeeping, say so honestly instead of forcing a lesson.
5. If a genuinely new reusable principle emerges, offer to capture it via Workflow 1.

## Gotchas

- Never list 5–7 vaguely related principles; one concrete lesson tied to specific files and lines beats seven abstract ones.
- Never analyze unchanged files when extracting lessons from a diff.
- Keep newly captured principles domain-agnostic in their statement and put the concrete repo context in the Example.

## Reference Materials

- Read [references/index.md](references/index.md) when capturing, searching, or applying catalogued principles.
- Read [references/se-principles.md](references/se-principles.md) before extracting lessons from git history or diffs.
- Read [references/anti-patterns.md](references/anti-patterns.md) when a diff shows structural smells or missed opportunities.
