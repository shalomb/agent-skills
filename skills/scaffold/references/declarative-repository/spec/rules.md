[← Spec](../README.md)

# Rules

Each rule is stack-neutral: say *what* must hold, never *which tool* makes it hold. Each level includes the levels below it. Rule numbers are stable IDs: new rules get the next number, wherever they sit.

## MUST · L0 Listed

| # | Rule |
|---:|---|
| 1 | Ship `catalog-info.yaml` with owner, lifecycle, `conformsTo` and `level`. |
| 2 | `README.md` gives integration steps and troubleshooting pointers. Ownership is in `CODEOWNERS`. |

## MUST · L1 Declared

| # | Rule |
|---:|---|
| 3 | Use only the terms defined in `GLOSSARY.md`. |
| 4 | Declare durable intent in `product/vision.md`. Shape each change as a brief in `briefs/` before or with the code. |
| 5 | Record invariants and rejected options as ADRs. Map context boundaries in `context-map.md`. |
| 6 | Declare the plane map ([Topology](topology.md)) and the ladder binding ([Feedback Ladder](feedback-ladder.md)) once in `catalog-info.yaml`. `AGENTS.md` links to them, routes each question type to one plane and states the truth order. Keep it short (*Ground Rules*, not *Obsess Over Rules*). |
| 7 | Follow the stack's idiomatic layout and practice. Record each deviation as an ADR, and never restate the idiom (bias by delta). |
| 8 | `CHANGELOG.md` links each entry to its brief, and structural changes also to ADRs. |
| 9 | A commit gate runs R0–R1 on every commit. It is deterministic, works offline and stays within its budget. Never bypass it; fix the cause. |
| 10 | Write links as [Links](trace-model.md#links) describes: IDs in code, portable relative links in docs, generated backlinks. |
| 31 | Close a brief (landed or dropped) in the pull request that finishes its change. Never edit a closed brief; supersede it. |

## MUST · L2 Traced

| # | Rule |
|---:|---|
| 11 | Write behaviour as black-box scenarios tagged to the brief that settled them. |
| 12 | Every link in [Trace Model](trace-model.md) has a marker and a gate in R1. |
| 13 | Mark guarded code with its ADR ID, using the file's own comment syntax. |
| 14 | Generate the reference role from machine-readable contracts. Never write it by hand. |
| 15 | A merge gate re-runs R0–R4 on the whole repo. Only the merge gate counts; local results are a convenience. |
| 16 | Each station has one entry point. The same command gives the same result locally and on the shared runner (*Offload Deterministic*). |
| 17 | A failing gate gives a short message naming what failed, the violated ID, and how to fix it (*Habit Hooks*), redirecting verbose raw logs out of stdout. |
| 18 | A flaky check leaves R0–R3 until it is fixed, and has a tracked issue. |

## MUST · L3 Federated

| # | Rule |
|---:|---|
| 19 | Declare every API you provide or consume in `catalog-info.yaml`. |
| 20 | Pin each consumed contract to a version and verify it with a contract test in R4. |
| 21 | Namespace IDs that cross repos: `<repo>:ADR-007`. |
| 22 | Link to org rules, gates and glossary. Never copy them. A local term that overrides an org term says why. |

## SHOULD · any level

| # | Rule |
|---:|---|
| 23 | Keep each file single-purpose and short. Load it on demand, not always. |
| 24 | Prefer STE prose for humans and structured data for machines. Never write the same fact twice by hand. |
| 25 | Groom knowledge on a schedule: merge duplicates, settle contradictions, sharpen with anchors, delete (*Memory Grooming*, *Learning Loop*). |
| 26 | Create new repos from the org template, so later template changes can be applied. Bring brownfield repos in with an overlay, one level at a time. |
| 27 | Cold-start and brownfield ratchet: an empty rung with no checks yet passes cleanly; a brownfield ratchet fails only on new violations and its baseline can only shrink (covering diff-only code health: no net increase in duplication, complexity, or dead exports, diff-size tripwires, and scheduled garbage-collection cleanup slices). |
| 28 | Run R2 on every save, and run R5 on a schedule. Measure ladder health ([Feedback Ladder](feedback-ladder.md)). |
| 29 | Keep link hops shallow: any artifact can be reached from `AGENTS.md` within 3 hops. |

## MAY

| # | Rule |
|---:|---|
| 30 | Move tooling meta-files into `.repo/`. |
