[← AGENTS](../AGENTS.md)

# Context Map

```mermaid
graph LR
  upstream["<upstream-repo>"] -->|provides <api>| this["<repo-name>"]
  this -->|provides <api>| downstream["<downstream-repo>"]
```

| Neighbour | Relation | Boundary | Contract | Pinned version |
|---|---|---|---|---|
| <repo> | upstream / downstream | ACL / Conformist / Published Language | <api> | <version> |

- **ACL:** translate at the edge; never leak neighbour types or IDs into this context.
- **Conformist:** adopt the upstream schema as-is.
- **Published Language:** exchange through a versioned shared contract.
