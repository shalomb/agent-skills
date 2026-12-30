---
name: farley-atdd
description: >
  Design and build Dave Farley's 4-layer Acceptance Test Driven Design (ATDD)
  harnesses — executable specifications, domain-specific language (DSL) with
  functional isolation and aliasing, protocol drivers, boundary stubs, and the
  outside-in double loop. Use when structuring acceptance tests, separating
  "what" from "how", building a test DSL or protocol driver, isolating parallel
  acceptance tests, handling async SUTs without sleeps, or wiring outer
  acceptance tests over inner unit TDD. Not for scoring Gherkin feature files
  (use adzic-bdd), running the inner unit red-green-refactor loop (use
  test-driven-development), auditing an existing test suite with the Farley
  Index (use farley-tdd), or reviewing a PR diff (use reviewing-adversarially).
---

# Farley Acceptance Test Driven Design (ATDD)

Acceptance tests are **executable specifications** asserting that the system
does what the business wants, from an external user's perspective. Treat ATDD
as a **design technique** that forces modularity, clear boundaries, and
testability — not a downstream QA activity.

## The 4-Layer Architecture

Enforce a strict one-way dependency flow (`1 -> 2 -> 3 -> 4`). Layer 1 must
never import Layer 3 drivers, UI/HTTP libraries, or Layer 4 internals.

| Layer | Owns | Changes Only When |
| :--- | :--- | :--- |
| **1. Test Cases (Executable Specs)** | **What** the system does in problem-domain language. Channel-agnostic. Zero selectors, URLs, SQL, or waits. | Business requirements change |
| **2. Domain-Specific Language (DSL)** | Shared domain verbs, sensible defaults hiding incidental setup (`Params`), and per-test runtime aliasing (`DslContext`). | Domain vocabulary or defaults evolve |
| **3. Protocol Drivers & Boundary Stubs** | **How** to talk to the SUT (UI/WebDriver, HTTP/REST, CLI, messaging) and how to configure external dependency stubs. | UI, transport protocol, or external wire format changes |
| **4. System Under Test (SUT)** | The real deployable artifact, exercised **black-box** through public interfaces with its own real database/components. | Implementation changes |

Read [references/four-layer-patterns.md](references/four-layer-patterns.md) when
implementing `Params` defaults, `DslContext` aliasing, swappable protocol
drivers, external boundary stubs, or bounded async polling.

## Outside-In Double Loop

Copy this checklist when implementing a new user-visible behaviour:

```
- [ ] 1. Write one failing Layer 1 acceptance test (outer RED)
- [ ] 2. Add minimal Layer 2 DSL verbs and Layer 3 driver/stub hooks so it fails for the right business reason
- [ ] 3. Drop into inner unit TDD (test-driven-development) to build the production code
- [ ] 4. Run the outer acceptance test until GREEN against the real SUT interface
- [ ] 5. Refactor code and test infrastructure while keeping both loops GREEN
```

## Core Practices

- **Separate what from how:** Express Layer 1 tests exclusively in domain terms
  (`invoices.submitInvoice("payee: Acme", "amount: 100")`). Keep all routes,
  status codes, DOM selectors, and serialization inside Layer 3 drivers.
- **Keep the DSL even over clean APIs:** Executable specifications operate at a
  different abstraction level than programmatic APIs. The DSL insulates specs
  when the API evolves.
- **Functional isolation via aliasing:** Never rely on global database wipes
  between tests. Generate unique runtime identifiers per test in `DslContext`
  so parallel and repeated runs operate on isolated entities in the same SUT,
  and decode aliases back to readable names in failure messages.
- **Stub external systems at the boundary:** Run the SUT's own components and
  database for real; replace only external third-party systems with controllable
  stubs driven through their own Layer 2 DSL + Layer 3 driver. Verify external
  boundaries with targeted contract tests rather than fragile shared integrated
  environments.
- **Bounded polling for async systems:** Never use fixed `sleep()` calls. Poll
  the SUT through a bounded-timeout helper inside Layer 3 until the expected
  state arrives or the timeout fails the test cleanly.
- **Internal code DSL by default:** Prefer writing Layer 1 tests directly in
  code against an internal DSL. When stakeholders need Gherkin `.feature` files
  (`adzic-bdd`), keep step definitions as a thin Layer 1 wrapper calling the
  exact same Layer 2 DSL.
- **Pipeline placement:** Run fast unit tests in the commit stage (`< 5 min`)
  and run the automated acceptance suite against the packaged release candidate
  in the acceptance stage (`< 30–45 min`, 100% passing release gate).

## Gotchas

- **Leaking "how" into specs or step definitions:** Putting URLs, JSON keys,
  SQL, or CSS/XPath selectors in Layer 1 causes hundreds of tests to break on
  routine UI or API refactors. Push all mechanics down to Layer 3.
- **Skipping the DSL for a "simple" API:** Direct API calls in test cases bake
  request shapes and incidental required fields into every test. Use `Params`
  defaults in Layer 2 so each test specifies only what matters to its rule.
- **Weakening Layer 1–2 to get green:** When a refactor changes *how* the SUT
  works, update Layer 3 protocol drivers only. Do not relax Layer 1 assertions
  or redefine Layer 2 domain verbs to hide a broken implementation.
- **Fixed `sleep()` waits:** Arbitrary sleeps make suites slow when the SUT is
  fast and flaky when CI is under load. Always use bounded polling in Layer 3.
- **Shared SUT on time-travel tests:** Functional aliasing isolates data, not
  wall clocks. Tests that manipulate system time must each run against a
  dedicated SUT instance.
- **Over-testing the DSL:** Keep the DSL simple enough that individual verbs do
  not need their own unit tests; use TDD only for shared, reusable test
  infrastructure (such as `Params`, `DslContext`, or polling utilities).
- **Stopping at green unit tests:** Unit TDD verifies developer intent; it does
  not prove the packaged system works end-to-end. A feature is done only when
  the outer acceptance test passes against the real black-box interface.

## Related Skills

- `adzic-bdd` — Authoring and scoring Gherkin `.feature` specifications (Layer 1).
- `test-driven-development` — Inner Red-Green-Refactor unit TDD loop.
- `farley-tdd` — Auditing an existing test suite with the Farley Index.
- `reviewing-adversarially` — Reviewing diffs and PRs (including ATDD oracle checks).
