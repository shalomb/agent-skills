# 0006. Onboarding-first information architecture and interactive graph UX

- Status: Accepted
- Date: 2026-11-02
- Context: /understand design session, nodes `ux.section-hierarchy`, `ux.graph-interactivity`, `ux.navigation-sidebar` ([decision tree](../explanation/understand/decision-tree.md))

| Y-statement | |
| :-- | :-- |
| In the context of | presenting a repository report to onboard people and AI agents quickly |
| facing | cognitive overload from raw file lists and immediate canvas dumps before understanding context |
| we decided for | an onboarding-first reading order (System Context -> Architecture & Containers -> Interactive Graph -> Key Flows -> Glossary), node selection cards on tap, and sidebar quick links |
| and neglected | placing the interactive graph first; instant file navigation on single tap; dumping all file paths in plain sight |
| to achieve | an immediate 30-second conceptual grasp of what the system does before drilling into graph topology |
| accepting that | users must scroll past high-level architectural context to reach the interactive graph |
| because | when developers and agents run `/understand`, they need answers to *"What is this system? What are its boundaries and entry points?"* before exploring raw file graphs |
| revisit when | user research shows users only want graph visualization without reading architecture sections |

## Decision drivers

- DRV-01 30-second onboarding: immediate understanding of domain purpose and container boundaries.
- DRV-02 High-fidelity graph exploration: tap-to-inspect card with action buttons, preventing accidental page navigation.
- DRV-03 Global and external orientation: sidebar provides immediate jumps back to `/r/understand/` catalog and GitHub remote.
- DRV-04 Clean visual hierarchy: zero unorganized raw file lists cluttering the primary reading path.

## Options

| Option | DRV-01 | DRV-02 | DRV-03 | DRV-04 |
| :-- | :-: | :-: | :-: | :-: |
| **Onboarding-first hierarchy + Node cards** | yes | yes | yes | yes |
| Graph-first layout + single-tap redirect | no | no | no | no |
| Raw file list dump | no | no | no | no |

## Consequences

- Section order is:
  1. `System Context` (Domain purpose, entry points, C4Context Mermaid diagram)
  2. `Architecture & Containers` (Subsystems, tech stack, C4Container Mermaid diagram)
  3. `Interactive Graph` (Cytoscape canvas with search, kind filter, and tap inspector card)
  4. `Key Flows & Dependencies` (Hub analysis and execution pathways)
  5. `Glossary` (Bounded contexts, collision resolution, and draft patch)
- The raw textual node list under the graph canvas is removed or encapsulated in a clean drawer.
- The sidebar masthead includes quick links back to the Catalog SPA (`/r/understand/`) and external GitHub repository.
