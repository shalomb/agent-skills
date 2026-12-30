[← Spec](../README.md)

# Tensions

| Pair | Unchecked failure | Resolve by |
|---|---|---|
| product vs architecture | mud ⟷ ivory tower | shape both in one brief; ADR or a spike in the brief's `rounds/` before code |
| brief vs scenarios | briefs read as living spec and rot ⟷ the why is lost | briefs are closed records; scenarios are behaviour truth; scenarios tag their brief |
| specs vs code | diagrams turn into wall art | *Diagrams-as-Code* + fitness checks in CI |
| scenarios vs code | brittle, coupled tests | scenarios test only at the context boundary |
| internal vs public docs | leaks ⟷ stale docs | generate reference, gate how-to on scenarios |
| static docs vs synthesis | token bloat | terse sources; synthesise the rest (*Semantic Zoom*) |
| industry idiom vs local bias | re-taught basics ⟷ silent local quirks | default to idiom; state only deltas, each with an ADR |
| local vs org | snowflake repos ⟷ rigid template | inherit by link; local overrides are declared with a reason |
| speed vs thoroughness | slow hooks get skipped ⟷ defects escape | cheap rungs in the inner loop, full ladder at the merge gate ([Feedback Ladder](feedback-ladder.md)) |
