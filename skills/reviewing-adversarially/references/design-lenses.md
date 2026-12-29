# Adversarial Design Lenses

Load this reference when evaluating module boundaries, trust/error/resource
boundaries, domain integrity, compatibility, or AI-authored failure modes.
Every finding must still satisfy *Evidence-First*: name a concrete input,
caller, or failure mode.

## 1. Deep Modules & Seams (`codebase-design`)

Judge structure by complexity hidden per unit of interface, not by file count:

- **Shallow module / pass-through wrapper:** does the new class or function
  expose an interface nearly as complex as its implementation, or just forward
  arguments with renamed parameters?
- **Misplaced seam:** do callers and tests cross the same public interface? If
  tests must mock internal collaborators or reach into private state, the seam
  is in the wrong place.
- **Eroded locality:** did the change split tightly coupled logic across files
  so a reader must jump between modules to verify one invariant?
- **Hotspot appending (*Split Before Appending*):** does the diff bolt another
  branch onto an already oversized or high-fan-in file instead of extracting a
  cohesive deep seam?

## 2. Trust, Error & Resource Boundaries (`software-design-principles`)

Focus adversarial energy on boundaries where assumptions break:

- **Parse, don't pass raw primitives:** are untrusted inputs (CLI args, HTTP
  payloads, env vars, external API JSON, file contents) validated at the
  boundary rather than assumed deep inside?
- **Entry-to-sink taint tracing:** trace untrusted input all the way to
  sensitive sinks (shell execution, SQL/GraphQL queries, filesystem paths,
  outbound HTTP/SSRF, logs, exception messages). Check that secrets, tokens,
  or PII are not leaked into logs or errors.
- **Never-Cut Floor:** check for swallowed write errors, bare `except: pass`,
  silent fallbacks that hide broken state, hardcoded credentials, or missing
  auth/least-privilege checks.
- **CI & supply-chain boundaries:** for workflow or dependency changes, check
  overbroad `permissions`, untrusted `pull_request_target` script injection,
  and unpinned or unnecessary new dependencies.
- **Principle of Least Surprise:** do exit codes, return types, defaults, and
  error messages match caller expectations and repo conventions? Does a script
  exit `0` when it actually failed?
- **Partial failure, concurrency & resource lifecycle:** what state is left
  behind if step 2 of 3 fails? Check for missing timeouts/cancellation on HTTP
  or subprocess calls, unclosed file handles/connections, non-idempotent
  retries, and unexpected `None`/empty collections.
- **Declared Load (*Commensurate Scaling*):** check for check-then-write races,
  N+1 queries, unbounded memory/disk growth, or quadratic loops *only where the
  declared (or stated) load crosses them*.

## 3. Domain, Compatibility & Operability

- **Ubiquitous language (`domain-modeling`):** if `GLOSSARY.md` exists, flag
  new symbols or docs that invent synonyms for defined domain terms or blur
  bounded contexts.
- **ADR compliance (`architecture-decision-records`):** if `docs/adr/` exists,
  check whether the change silently violates an `Accepted` decision without
  superseding it.
- **Backwards compatibility & reversibility:** for schema migrations, API wire
  formats, CLI flags, config/env defaults, or IaC state, check expand-contract
  safety, breaking changes, and rollback without data loss.
- **Failure diagnosability:** when an error path fires in production, does it
  surface enough context (operation, target, cause) to diagnose without a
  debugger?
- **Duplication (*Consolidate on the Third Copy*):** tolerate one deliberate
  copy when callers may diverge; flag a third unmarked copy of non-trivial
  logic and name the existing copies.
- **Recurring mechanical defects (*Ratchet, Don't Lecture*):** if the same
  mechanical issue keeps appearing (untyped casts, swallowed errors, nested
  ternaries), propose a lint rule or diff ratchet rather than another prose
  comment.

## 4. Common Agent-Authored Failure Modes

When reviewing code written with or by coding agents, probe specifically for:

- **Half-wired changes:** a new CLI flag, config key, or parameter added in one
  layer and never read downstream; or one call site updated while sibling call
  sites still use the old contract.
- **Silent failure suppression:** `except Exception: pass`, fallback defaults
  that mask misconfiguration, or scripts returning exit code `0` after printing
  an error.
- **Hallucinated or stale API assumptions:** flags, methods, or env vars that
  do not exist in the installed library or CLI version (verify in Pass 2).
- **Speculative indirection & drive-by scope creep:** single-implementation
  abstractions, unused compatibility shims, or unrelated refactors mixed into a
  targeted fix.
- **Self-confirming tests:** tests asserting mock call counts or mirroring the
  implementation line-for-line rather than verifying real behaviour.
