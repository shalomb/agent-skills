---
name: prove
description: Try to falsify a claim or hypothesis with the cheapest sufficient method, and return PROVEN only when a check that could have failed now passes. Use when the user says prove, verify this claim, is it really true, or wants evidence for a behaviour, cause, refactor or design claim.
metadata:
  disable-model-invocation: "true"
---

# Prove

Popperian: attack the claim, and call it proven only when it survives a check that **could have failed**. The `/prove` pi extension (component `prove-system` in the pi-extensions repo) owns the state machine, dialogs and ledger. This skill is the judgement layer the model follows.

## Process

1. **Sharpen.** Restate the claim as a falsifiable hypothesis: what would refute it, what is out of scope. Ask via `ask_user_question` only if the claim is truly ambiguous.
2. **Classify and pick methods, cheapest tier first** (see [methods](references/methods.md)). Tier 0 is mechanical and needs no model. Climb a tier only when the lower one returns UNDECIDABLE.
3. **Attack first.** Run the check built to break the hypothesis: red at the base commit, a negative control, a mutation that must flip it. A check that was already green before the change proves nothing.
4. **Verdict:** `PROVEN`, `DISPROVEN`, `PARTIAL` or `UNDECIDABLE`, with evidence (real command output), which methods agreed, and residual risk.
5. **Keep.** Prefer extending an existing test over adding one; propose it and write only with the user's approval. Capture surprises with `software-design-principles`.

## Rules

- No verdict without something that could have failed.
- One method agreeing is not proof. Model opinion and `fusion_*` are advisory: they can make a verdict PARTIAL, never PROVEN or DISPROVEN.
- Compose with, do not duplicate, `/goal` (a proof can seed a done_check), `test-driven-development`, `systematic-debugging` and `verification-before-completion`.
- Reports and the ledger live outside the repo (`${XDG_CACHE_HOME:-~/.cache}/agent-skills/prove/<repo>/`); only kept checks enter the repo.
