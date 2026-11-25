# Declarative Repository

> A bounded-context repo where every plane **constrains**, **proves** or **projects** another, and `AGENTS.md` routes humans and agents along the same path to the truth.

Stack-neutral and tool-neutral. Adopt it one [level](spec/ecosystem.md#compliance-levels) at a time.
Pattern names in *italics* are [Augmented Coding Patterns](https://ai-coding-patterns.dev/). They are semantic anchors: read the pattern, don't restate it here.

## Why

| Obstacle / anti-pattern | Repo answer |
|---|---|
| Intent and "why not" get lost (Chesterton's Fence) | `product/` + `architecture/ADRs/` + *Decision Guards* |
| *Context Rot*, *Excess Verbosity* | Small composable files, loaded on demand (*Knowledge Composition*, *Reference Docs*) |
| *Distracted Agent* | One plane per question; `AGENTS.md` routes (*Focused Agent*) |
| *Silent Misalignment* | Contracts locked before code (*Check Alignment*, *Approved Scenarios*) |
| Drift between docs, diagrams and code | Mechanical gates (*Offload Deterministic*, *Habit Hooks*) |

## Map

| Read | For |
|---|---|
| [Topology](spec/topology.md) | fixed knowledge planes, mapped code roles, bias by delta |
| [Trace Model](spec/trace-model.md) | intent and constraint chains, IDs, links |
| [Feedback Ladder](spec/feedback-ladder.md) | change loop, rungs R0–R5, inner and outer gates |
| [Ecosystem](spec/ecosystem.md) | `catalog-info.yaml`, the org graph, compliance levels L0–L3 |
| [Rules](spec/rules.md) | numbered MUST, SHOULD and MAY rules by level |
| [Tensions](spec/tensions.md) | forces to balance, and how |
| [Glossary](GLOSSARY.md) | terms used in this spec |
| [ADRs](ADRs/) | why the spec is shaped this way |
| [Template](template/) | an L1 skeleton to copy into a new or existing repo |

## Open Questions

- **OQ-1** Knowledge quality over quantity: which metric? Candidates are orphaned links, hotspot churn (*Surface Change Attractors*) and agent struggle (*Canary in the Code Mine*).
- **OQ-2** Intentional vs emergent view: how do we diff `traces.mmd` against the calculated design?
- **OQ-3** Who owns the org glossary, and how do context-local terms get promoted into it?
- **OQ-4** Detecting undeclared deviations needs an idiom baseline per stack. Where does it live: org-level stack profiles, or the template?
