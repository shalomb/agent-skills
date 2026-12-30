---
name: wizard
description: Generate an interactive bash wizard that walks a human through steps only they can perform. Use when provisioning infrastructure, setting up credentials or CI secrets, walking an unfamiliar third-party dashboard, or running a one-off migration or cutover. Not for steps the agent can automate directly or run non-interactively.
---

# Wizard

> **Base definition:** Inherits from Matt Pocock's `wizard` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/wizard/SKILL.md`. Run `make sync-upstream` to refresh upstream.

A **wizard** is an interactive bash script that walks a human step-by-step through manual procedures that only they can perform (cloud consoles, secret generation, interactive approvals, cutovers). Refer to the cached upstream file for the core stage-mapping process and UX template.

## Local Overrides & Biases

### 1. Template Resolution
- Upstream template lives at: `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/wizard/template.sh`.
- When generating a wizard script, copy or adapt from this cached template.

### 2. Modern CLI Overrides & Shell Safety
- All generated scripts must follow strict bash hygiene: `set -euo pipefail`.
- Use modern CLI tools where applicable (`gh` for GitHub, `op` / `pass` for local password managers).
- Avoid legacy tools (`find`, `grep`) within generated scripts; prefer `fd`, `rg`, or pure bash parameter expansions.

### 3. Verification & Guardrails
- Always run `bash -n <script>` and `shellcheck <script>` before presenting the wizard to the human.
- Mark scripts with executable permissions (`chmod +x`).
- Never attempt to run interactive wizards in non-interactive agent shells; direct the human to execute it in their own terminal pane.

## Gotchas

- Upstream's `template.sh` lives under `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/wizard/template.sh`, not inside this repo's `skills/wizard/`.
- Always pass `bash -n` and `shellcheck` before handing the script to the user, and never run an interactive wizard inside an agent shell.

