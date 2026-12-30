[← Spec](../README.md)

# Ecosystem

Each repo is one node in the org graph. It **declares** itself, **inherits** shared material and **links** out.

```text
org template ──instantiates──► repo ◄──inherits── org rules, gates, glossary
                                │
                     declares   ▼
                       catalog-info.yaml ──feeds──► org catalog ──routes──► agents
                                │
              provides ⇄ consumes (pinned, contract-tested) ⇄ other repos
```

`catalog-info.yaml` holds: `owner`, `system`/`domain`, `lifecycle`, `providesApis`, `consumesApis`, `dependsOn`, and annotations for `conformsTo: declarative-repo@<ver>`, `level: L<n>`, the plane map and the ladder binding.

## Compliance Levels

A repo adopts the spec gradually. It declares its level in `catalog-info.yaml`, and an org gate checks it. Each level includes everything below it.

| Level | Meaning | Rules |
|---|---|---|
| **L0 Listed** | the org can find it and knows who owns it | 1–2 |
| **L1 Declared** | intent, language, layout, decisions and the commit gate are in place | 3–10, 31 |
| **L2 Traced** | behaviour and invariants are proven at the merge gate | 11–18 |
| **L3 Federated** | it is a good neighbour across repos | 19–22 |

Next: [Rules](rules.md)
