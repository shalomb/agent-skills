# Declarative Repository

> A bounded-context repo where every plane **constrains**, **proves** or **projects** another, and `AGENTS.md` routes humans and agents along the same path to the truth.

Stack-neutral and tool-neutral. Adopt it one [level](spec/ecosystem.md#compliance-levels) at a time.
Pattern names in *italics* are [Augmented Coding Patterns](https://ai-coding-patterns.dev/). They are semantic anchors: read the pattern, don't restate it here.

## Why

| Obstacle / anti-pattern | Repo answer |
|---|---|
| Intent and "why not" get lost (Chesterton's Fence) | `product/` + `briefs/` + `architecture/ADRs/` + *Decision Guards* |
| *Context Rot*, *Excess Verbosity* | Small composable files, loaded on demand (*Knowledge Composition*, *Reference Docs*) |
| *Distracted Agent* | One plane per question; `AGENTS.md` routes (*Focused Agent*) |
| *Silent Misalignment* | Contracts locked before code (*Check Alignment*, *Approved Scenarios*) |
| Drift between docs, diagrams and code | Mechanical gates (*Offload Deterministic*, *Habit Hooks*) |

## Map

| Read | For |
|---|---|
| [Topology](spec/topology.md) | fixed knowledge planes, briefs, mapped code roles, bias by delta |
| [Trace Model](spec/trace-model.md) | intent and constraint chains, IDs, links |
| [Feedback Ladder](spec/feedback-ladder.md) | change loop, rungs R0–R5, inner and outer gates |
| [Ecosystem](spec/ecosystem.md) | `catalog-info.yaml`, the org graph, compliance levels L0–L3 |
| [Rules](spec/rules.md) | numbered MUST, SHOULD and MAY rules by level |
| [Tensions](spec/tensions.md) | forces to balance, and how |
| [Glossary](GLOSSARY.md) | terms used in this spec |
| [ADRs](ADRs/) | why the spec is shaped this way |
| [Template](template/) | an L1 skeleton to copy into a new or existing repo |

## Settled Design Questions (`OQ-1..OQ-4`)

- **OQ-1 (Knowledge quality over quantity):** Combine three 0-LLM signals rather than a single count: (1) static graph hygiene (`R1` link lint, `G6` glossary misses, stale `shaping` briefs, `rule_trigger_rate` / entropy review cards), (2) **agent struggle** (`uncertainty_kind: "epistemic"` stops in [[gaia/specs/contracts/receipt-schema]] and `Active-Prompt` clarification spikes per module, feeding 0-LLM known-error lookup before re-prompting), and (3) high-churn hotspots that repeatedly trigger `epistemic` stops (*Canary in the Code Mine* + *Surface Change Attractors*).
- **OQ-2 (Intentional vs. emergent diff):** Do not diff Mermaid text. Emit normalized edge sets `{(from, relation, to)}` from both intentional sources (`context-map.md`, `briefs/`, `ADRs/`, `catalog-info.yaml`) and emergent static graphs (comment-stripped AST/import graph + git `Serves:` trailers), then diff the two sets in `R1` to report **undeclared edges** (emergent not in intent) and **dead intent** (declared not in code).
- **OQ-3 (Org glossary ownership & promotion):** Keep terms local to their bounded-context `GLOSSARY.md` until `>=2` bounded contexts share them across a contract/trace boundary (or a cross-repo `G6` collision occurs). A Plane-2 / human steward promotes the term to the org glossary; local repos delete their duplicate definition and link upstream.
- **OQ-4 (Stack idiom baseline home):** Live in **org-level stack profiles** (portable Rung-2 skill/linter packs) pinned by version/SHA in `catalog-info.yaml` — never copy-pasted into repo templates, where baselines immediately drift and violate [[gaia/specs/declarative-repository/ADRs/DR-ADR-002-bias-by-delta|DR-ADR-002]] (*Bias by delta*).
