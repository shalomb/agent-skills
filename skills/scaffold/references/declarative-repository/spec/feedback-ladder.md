[← Spec](../README.md)

# Feedback Ladder

## Change Loop

```text
 brief ──► tension check ──► lock contract ──► build ──► land
(briefs/,   (ADR conflict?   (scenarios,       (code +    (close brief,
 shaping)    → new ADR or     contracts)        tests      reference,
             spike in the                       until      CHANGELOG,
             brief's rounds/)                   gates      GLOSSARY)
                                                green)
```

Agent loop for one task: **Sense → Route → Plan → Verify → Materialise**.

## Ladder

Fast inner loop for focus, thorough outer loop for safety. Each rung is defined by its **properties**, not by a tool. The plane map binds each rung to the stack's own commands.

```text
        INNER LOOP · seconds · local                      OUTER LOOP · minutes+ · shared
 edit ──► commit gate ───────────► push ──► merge gate ─────────► main ──► scheduled
 R0,R2    R0–R1 (+R2) on the change set     R0–R4 on the whole repo        R5
 advisory MUST · offline · in budget        MUST · authoritative           SHOULD
   ▲                                                                        │
   └──────────── escaped defect → add a cheaper check to an earlier rung ◄──┘
```

| Rung | Catches | Budget | Properties |
|---|---|---|---|
| **R0 Shape** | syntax, format, secrets, malformed IDs | < 2 s | deterministic, offline |
| **R1 Static** | types, lint, boundaries, [Trace Model](trace-model.md) link gates | < 10 s | deterministic, offline |
| **R2 Impact** | last-failed tests + tests affected by the change | < 30 s | deterministic, local |
| **R3 Fast** | all unit tests + scenarios | minutes | parallel, no network |
| **R4 Integration** | adapters, contracts, slow tests | minutes+ | may use sandboxes |
| **R5 Deep** | end-to-end, fuzz, property search, drift, hotspots | hours | scheduled, may be non-deterministic |

**Cold start:** an empty rung with no checks yet passes cleanly (Rule 27).
**Ladder health:** ≥ 80 % of failures happen in the first 20 % of run time. A defect caught late (or after merge) means an earlier rung is missing a check. Add one (*Learning Loop*).

## Placing a check

Put each check on the earliest rung its properties allow.

| Property | Pushes the check later when it is… |
|---|---|
| speed | slow |
| determinism | flaky or non-deterministic |
| dependencies | needs network, cloud or a sandbox |
| scope | needs the whole system |
| cost | paid compute or credits |
| proximity | unrelated to the current change (R2 selects only what the change affects) |

## Deep checks (R5)

Optional. Use them where the risk justifies the cost.

- **Property search**: a short run in R3, a long run in R5.
- **Fuzzing**: assert "no crash" first. This is a cheap safety net for brownfield code.
- **Oracle**: run the old and new implementations on the same inputs, and fail on any difference. Use it during large refactors.
- **Drift and hotspots**: compare `traces.mmd` with the code, and mine history for change attractors (*Surface Change Attractors*).
- **Semantic drift**: compare only the diff against the linked brief and ADRs to catch intent drift that structural R1 link gates miss (optional outer-loop or R5 check; never in R0–R3).

Next: [Ecosystem](ecosystem.md)
