[← Spec](../README.md)

# Topology

The spec fixes only the **knowledge planes**. Code planes are **roles**. Each repo maps the roles to the idiomatic layout of its stack.

```text
<repo>/                           FIXED: the same in every stack
├── catalog-info.yaml             # ecosystem identity + plane map
├── AGENTS.md                     # control plane: routing, truth order  (Ground Rules)
├── GLOSSARY.md                   # ubiquitous language                  (Semantic Anchors)
├── product/                      # WHAT & FOR WHOM: vision.md, prds/, discovery/
├── architecture/                 # HOW & WHY NOT: ADRs/, specs/, rounds/
├── README · CONTRIBUTING · SECURITY · CHANGELOG · CODEOWNERS
└── … stack-native layout …       MAPPED: roles below, where the stack's own conventions put them
```

| Role | Plays | Example homes (illustrative only) |
|---|---|---|
| **code** | realisation | `src/`, `cmd/`+`internal/`, `modules/`, `packages/` |
| **scenarios** | black-box behaviour proof | `features/`, `spec/`, `examples/` |
| **tests** | unit + integration proof | `tests/`, colocated, inline |
| **fitness** | invariant checks | a test suite, a policy folder, a lint config |
| **contracts** | machine-readable interface | schema files, generated interface definitions |
| **reference** | generated docs projection (Diátaxis) | `docs/reference/`, a docs site |

The **plane map** binds each role to paths. It is declared once in `catalog-info.yaml`, and `AGENTS.md` links to it. A role with no path means "not used here" (for example, no `contracts` in a CLI-only repo).

### Bias by delta

```text
 Local     context ADRs: deltas only          ← this repo, with a reason
 Org       rules · gates · glossary           ← inherited by link
 Industry  idiomatic stack practice           ← agent already knows it; never restated
```

Each layer writes only how it **differs** from the layer below. If nothing is stated, the stack's idiomatic practice applies. That keeps agents fast (no re-teaching) and keeps the local context explicit (no *Silent Misalignment*).

Next: [Trace Model](trace-model.md)
