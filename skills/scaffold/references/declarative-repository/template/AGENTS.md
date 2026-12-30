# AGENTS.md

Industry idiom for this stack applies unless an ADR says otherwise.
Plane map and ladder commands: [catalog-info.yaml](catalog-info.yaml).
Terms: [GLOSSARY.md](GLOSSARY.md).

## Route

| Question | Read |
|---|---|
| Why does this exist? Who is it for? | [product/vision.md](product/vision.md) |
| What is changing, and why now? | [briefs/](briefs/) (status *shaping*) |
| Why did it change? | [briefs/](briefs/) (status *landed*), by the ID in the commit trailer or scenario tag |
| Why is it built this way? What is forbidden? | [architecture/ADRs/](architecture/ADRs/) |
| What are its neighbours? | [architecture/context-map.md](architecture/context-map.md) |
| How does it behave? | the `scenarios` role |
| What is its public contract? | the `contracts` and `reference` roles |

## Truth order

When sources disagree: passing scenarios and fitness checks > ADRs > the shaping brief > landed briefs > prose docs.
Report the conflict; do not resolve it silently.

## Before you commit

Run the `commit` station. Never bypass it; fix the cause.
Name the brief in a commit trailer: `Refs: BR-012`.
A code comment with an ADR ID is a guard: read the ADR before you change that code.

## Local deltas

<!-- List deviations from industry idiom here, one line each, with the ADR ID. Keep this file short. -->
