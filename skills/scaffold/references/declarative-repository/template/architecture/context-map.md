[← AGENTS](../AGENTS.md)

# Context Map

```mermaid
graph LR
  upstream["<upstream-repo>"] -->|provides <api>| this["<repo-name>"]
  this -->|provides <api>| downstream["<downstream-repo>"]
```

| Neighbour | Relation | Contract | Pinned version |
|---|---|---|---|
| <repo> | upstream / downstream | <api> | <version> |
