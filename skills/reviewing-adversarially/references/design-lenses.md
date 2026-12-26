# Adversarial Design Lenses

Load this reference when evaluating module boundaries, trust/error boundaries,
domain terminology, or test honesty. Every finding must still satisfy
*Evidence-First*: name a concrete input, caller, or failure mode.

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

## 2. Trust, Error & Scale Boundaries (`software-design-principles`)

Focus adversarial energy on boundaries where assumptions break:

- **Parse, don't pass raw primitives:** are untrusted inputs (CLI args, HTTP
  payloads, env vars, external API JSON, file contents) validated at the
  boundary rather than assumed deep inside?
- **Entry-to-sink taint tracing:** for any untrusted input, trace it all the
  way to sensitive sinks (shell execution, SQL/GraphQL queries, filesystem
  paths, outbound HTTP/SSRF, logs) rather than checking only the entry point.
- **Never-Cut Floor:** check for swallowed write errors, bare `except: pass`,
  silent fallbacks that hide broken state, hardcoded credentials, or missing
  auth/least-privilege checks.
- **Principle of Least Surprise:** do exit codes, return types, defaults, and
  error messages match caller expectations and repo conventions? Does a script
  exit `0` when it actually failed?
- **Failure & concurrency modes:** what happens on timeout, partial write,
  unexpected `None`/empty collection, or retry (is the operation idempotent)?
- **Declared Load (*Commensurate Scaling*):** check for check-then-write races,
  N+1 queries, unbounded memory/disk growth, or quadratic loops *only where the
  declared (or stated) load crosses them*.

## 3. Domain & Architectural Integrity

- **Ubiquitous language (`domain-modeling`):** if `GLOSSARY.md` exists, flag
  new symbols or docs that invent synonyms for defined domain terms or blur
  bounded contexts.
- **ADR compliance (`architecture-decision-records`):** if `docs/adr/` exists,
  check whether the change silently violates an `Accepted` decision without
  superseding it.
- **Backwards compatibility & reversibility:** for schema migrations, API wire
  formats, CLI flags, or IaC state, check expand-contract safety, breaking
  changes, and whether the change can be rolled back without data loss.
- **Duplication (*Consolidate on the Third Copy*):** tolerate one deliberate
  copy when callers may diverge; flag a third unmarked copy of non-trivial
  logic and name the existing copies.
- **Recurring mechanical defects (*Ratchet, Don't Lecture*):** if the same
  mechanical issue keeps appearing (untyped casts, swallowed errors, nested
  ternaries), propose a lint rule or diff ratchet rather than another prose
  comment.

## 4. Test Honesty & Falsification

- **Mutation check:** if you reverted the production fix or flipped a branch,
  would at least one new or updated test fail? A test that stays green proves
  nothing.
- **Real path vs mocked-away logic:** do tests exercise the real behaviour
  through the seam, or do mocks re-implement the expected answer?
- **Handoffs:** for a full test-suite rubric audit, compose with
  `test-design-review`. For a high-stakes or disputed correctness/refactor
  claim ("this refactor preserves behaviour"), compose with `prove`.

## 5. Common Agent-Authored Failure Modes

When reviewing code written with or by coding agents, probe specifically for:

- **Half-wired changes:** a new CLI flag, config key, or parameter added in one
  layer and never read downstream; or one call site updated while sibling call
  sites still use the old contract.
- **Silent failure suppression:** `except Exception: pass`, fallback defaults
  that mask misconfiguration, or scripts returning exit code `0` after printing
  an error.
- **Speculative indirection:** single-implementation abstractions, unused
  compatibility shims, or premature configurability with no second caller.
- **Self-confirming tests:** tests asserting mock call counts or testing only
  the happy path that mirrors the implementation line-for-line.
