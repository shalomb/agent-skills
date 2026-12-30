---
name: scaffold
description: Apply the declarative-repository spec to a new or existing repo at a compliance level (default L1). Use when the user wants to scaffold a repo, add AGENTS.md, GLOSSARY.md, vision and ADRs in a consistent layout, or adopt the declarative-repository spec.
metadata:
  disable-model-invocation: "true"
---

# Scaffold

Apply the vendored [declarative-repository](references/declarative-repository/README.md) spec to a repo. It is stack- and tool-neutral: **fixed knowledge planes, mapped code roles, bias by delta**. This is a skill in its own right, not a proxy over upstream.

Read first (only as needed): [topology](references/declarative-repository/spec/topology.md), [ecosystem](references/declarative-repository/spec/ecosystem.md) (levels), [rules](references/declarative-repository/spec/rules.md), [DR-ADR-002 bias by delta](references/declarative-repository/ADRs/DR-ADR-002-bias-by-delta.md).

## Process

1. **Target and level.** Target is the current repo or a new directory the user names. Level defaults to **L1 Declared**; use L0 only if the user asks for the minimum. L2/L3 add behaviour (scenarios, merge gate, contracts), not template files: scaffold L1 first, then build those with the repo.
2. **Survey, don't move.** Read the repo's stack and layout (`codemap`). **Map code roles to the stack's idiom; never move files to fit the template.** Decide `code`, `scenarios`, `tests` (or `colocated`), `fitness`, `contracts`, `reference`, and the `commit` / `merge` station commands (e.g. `make test`). When using a 4-layer ATDD harness (`farley-atdd`), map Layer 1–2 (`specs/`, `dsl/`) to `scenarios`, Layer 3 (`drivers/`, `stubs/`) alongside `tests`, and layer-import checks to `fitness`. Show the proposed plane map and confirm with the user (`ask_user_question`).
3. **Copy the template** (never overwrites existing files):

   ```bash
   uv run skills/scaffold/scripts/scaffold.py --target <dir> --name <repo> --level L1 \
     --description "<one line>" --type <service|library|website|infrastructure> --owner <@org/team> \
     --role code=<path> --role tests=<path|colocated> --role commit="<cmd>" --role merge="<cmd>" \
     [--with-atdd]
   ```

   Pass `--with-atdd` on greenfield or ATDD-enabled repos to create the 4-layer
   directory skeleton (`tests/acceptance/{specs,dsl,drivers,stubs}/`,
   `tests/unit/`, `tests/fitness/`) and pre-fill `role.scenarios`, `role.tests`,
   and `role.fitness` in `catalog-info.yaml` (any explicit `--role` flag wins).
   It reports `created` / `skipped` files and which still hold `<placeholders>`. For skipped files (the repo already has a README, say), merge the template's required sections by hand instead.
4. **Fill the rest with judgment**, from the repo's real content, not invention:
   - `catalog-info.yaml`: finish the plane map and station commands.
   - `AGENTS.md`: keep the route table; list real deviations under *Local deltas*, each with an ADR ID. Fold any existing AGENTS.md content in rather than replacing it.
   - `GLOSSARY.md`: seed with terms the code and docs already use (`domain-modeling`).
   - `product/vision.md`: draft from the README and history; confirm with the user.
   - `architecture/ADRs/ADR-0000-*.md`: rename and fill to record the adoption itself.
5. **Bias by delta.** Follow industry idiom for the stack. Every deviation gets an ADR (`architecture-decision-records`) and a line in *Local deltas*; do not document what the idiom already says.
6. **Verify.** Re-run the script (it should report only `skipped`), confirm no `<placeholder>` remains in files you claim are filled, and run the repo's own `commit` station command.

## Notes

- Never copy the spec into the target repo; link to it by name and version (`declarative-repo@0.1`).
- Keep the vendored copy under `references/` in sync with the upstream spec by re-vendoring, not by editing it here.
