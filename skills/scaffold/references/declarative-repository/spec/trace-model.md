[← Spec](../README.md)

# Trace Model

Two chains and one projection. Each link has an ID marker that a script can check.

```text
Intent:      vision ─frames→ brief ─settles→ scenario ─proved by→ test ─exercises→ code
Constraint:  ADR invariant ─enforced by→ fitness check ─constrains→ code
Projection:  contract · scenario · spec ─project to→ reference
```

| Link | Marker (in the "to" artifact) | Gate |
|---|---|---|
| brief → scenario | `BR-012` tag | every landed brief that changes behaviour has ≥1 scenario |
| brief → ADR | `BR-012` in the ADR header | a landed brief that only changes structure names ≥1 ADR |
| scenario → test | the scenario is executable | no orphan or pending scenarios |
| ADR → fitness check | `ADR-007` in the check's name | every invariant ADR has ≥1 check |
| ADR → code | `ADR-007` guard comment (*Decision Guards*) | every guard resolves to an accepted ADR |
| term → all | entry in `GLOSSARY.md` | no unmapped synonyms |

Two views of one graph: humans read STE prose, tools read `architecture/specs/traces.mmd` (same typed links).

### Links

Links let a reader zoom out (to the reason) and zoom in (to the detail) one hop at a time (*Semantic Zoom*). Stable IDs are also anchors: one short token stands for a whole decision or rule.

| Kind | Form | Use in | Gate |
|---|---|---|---|
| **ID** | `ADR-007`, `BR-012`, `<repo>:ADR-007` | code comments, commits, scenarios, docs | resolves to one artifact (R1) |
| **Relative link** | standard Markdown link to a repo path or `#heading` | docs and knowledge files | target exists (R1) |
| **Term** | a glossary term, linked on first use per file | prose | term exists in `GLOSSARY.md` (R1) |
| **External** | URL pinned to a version or permalink | sources and specs | reachable (R5) |
| **Named practice** | an industry term (arc42, TDD London School), no link | anywhere | none: training data is the reference |

```text
 AGENTS.md ─► plane index ─► artifact ─► detail          (zoom in: relative links)
 code · test · scenario ──ID──► ADR · brief ──► vision    (zoom out: IDs)
 plane indexes, backlinks, traces.mmd, org catalog ◄── generated, never hand-written
```

- **Write the link once, from the "to" side.** Code names its ADR, a scenario names the brief that settled it, and a commit names its brief in a trailer (`Refs: BR-012`). Tools generate the reverse links.
- **Code comments carry IDs, never paths or URLs.** IDs survive renames and moves.
- **Link, don't copy.** If a fact lives elsewhere, link to it.
- **Every knowledge file links one level up and its children one level down.** No file is an orphan.
- **Portable syntax only.** A link must resolve without a specific editor or site generator.

Next: [Feedback Ladder](feedback-ladder.md)
