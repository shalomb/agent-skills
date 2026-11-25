# Methods by claim type

Cheapest tier first. Add a row to add a method.

| Claim type | Tier 0 (no model) | Higher tiers (advisory) |
|---|---|---|
| Behaviour ("X now works") | command red at base, green at head (`test-driven-development`) | none needed |
| Cause ("broke because Y") | reproduce, bisect (`systematic-debugging`, `git-forensics`) | strong model hypotheses |
| Design or safety ("refactor preserves behaviour") | characterisation test, `ast-grep` invariant, mutation | `bart-adversarial-reviewer`, `fusion_validate` |
| Test-suite trust | `farley-tdd` audit, mutation | none |
| Spec or design reasoning | none | `fusion_reason` |
| External fact | none | `google_search` / `web_fetch`, cited |
