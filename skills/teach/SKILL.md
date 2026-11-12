---
name: teach
description: Teach the user a new skill or concept, within this workspace.
metadata:
  disable-model-invocation: "true"
  argument-hint: "What would you like to learn about?"
---

# Teach

> **Base definition:** Inherits from Matt Pocock's `teach` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/teach/SKILL.md`. Run `make sync-upstream` to refresh upstream.

The user has asked you to teach them something. This is a stateful request: they intend to learn the topic over multiple sessions. Refer to the cached upstream file for foundational learning theory (Fluency vs. Storage Strength, desirable difficulty, zone of proximal development, and wisdom acquisition via communities).

## Local Overrides & Biases

### 1. Shadow Workspace Isolation
Teach from a **shadow workspace**, outside any repository, so lessons and learning records never pollute the project you happen to be in:
- Workspace root: `$WS = ${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/teach/<topic-slug>/` (unless current directory already contains `mission.md`).
- All workspace files (`mission.md`, `resources.md`, `notes.md`, `./learning-records/*.md`, `./lessons/*.html`, `./reference/*.html`, `./assets/*`) live inside `$WS`.

### 2. First Session: Diagnose Before Teaching
- With no learning records, never guess or lecture blindly. Run a short diagnostic (3–5 questions probing the core mission terms).
- Draft `mission.md` from context and confirm via `ask_user_question`.
- Record baseline findings as learning record `0001` before designing Lesson 1.

### 3. Local Library & Grounding
- **Calibre search**: Before web searches, check whether the user owns books on the topic using `calibre-lookup` if available.
- **System grounding**: Verify technical claims against the learner's actual tools, configs, and versions rather than abstract textbook setups.
- **Serving artefacts**: Present lessons as clean URLs via `urls.py <lesson path>` (`serve-artefacts` in-place mode) rather than attempting to launch desktop browsers.

