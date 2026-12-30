# Test Review Lens

Load this reference whenever the diff adds or modifies tests, or changes
production behaviour that requires tests. Every finding must still satisfy
*Evidence-First*: name the concrete test, failure mode, and minimal fix.

## 1. Honesty & Mutation Check

- **Mutation survival:** if you reverted the production fix or flipped a
  branch, would at least one new or updated test fail? A test that stays green
  proves nothing.
- **Mocked-away seam:** do tests exercise the real code path through the public
  interface, or do mocks re-implement the expected answer or patch out the
  function under test?
- **Tautological assertions:** flag `assert True`, asserting mocked return
  values back to themselves, or status-only checks that ignore the response
  body/side effect.

## 2. Behaviour Over Implementation (Farley + Adzic)

- **Public seam, not internals:** tests should survive internal refactoring.
  Flag assertions on private attributes (`._state`), internal helper patches,
  or call-count checks (`assert_called_once_with`, `verify(..., times(n))`) on
  internal collaborators.
- **High signal-to-noise:** every input, fixture, and assertion should visibly
  drive the outcome. Flag 30-line boilerplate setups or unused mock returns
  that hide what the test actually verifies.
- **Concrete domain examples:** prefer realistic domain inputs and boundary
  values over meaningless placeholders (`foo`, `bar`, `test1`) where the value
  carries domain meaning.
- **Intention-revealing names:** test names should state the rule or failure
  mode (`rejects_withdrawal_when_account_suspended`), not mechanics
  (`test_process_flag_false`).

## 3. Trustworthiness (Fast, Repeatable, Atomic)

- **Determinism (`Repeatable`):** flag uninjected wall clocks
  (`datetime.now()`, `time.time()`, `Date.now()`), unseeded randomness,
  timezone dependence, or shared mutable globals/DB state across tests.
- **Speed (`Fast`):** flag `sleep()` / artificial waits or live network/disk
  I/O inside unit tests. Do **not** fail integration or E2E tests on unit-test
  millisecond budgets.
- **Isolation (`Atomic`):** each test must be self-contained and fail for one
  clear reason. Flag order-dependent tests or assertions relying on implicit
  DB/filesystem ordering.
- **Legacy characterization exception:** do not penalize characterization tests
  pinning legacy behaviour for lacking ideal domain names when the test
  honestly guards a refactor.

## 4. Acceptance & ATDD Oracle Checks (when acceptance tests are touched)

- **Leaking "how" into Layer 1–2:** flag URLs, HTTP status codes, SQL queries,
  or DOM/CSS selectors inside acceptance specs, `.feature` files, or DSL verbs.
- **Driver short-circuiting the SUT:** flag protocol drivers that bypass the
  public interface, mutate internal DB tables for setup, or fake the expected
  outcome instead of exercising the real SUT.
- **Shared state & missing aliasing:** flag hardcoded entity IDs or global DB
  wipes that prevent parallel/repeated runs; require per-test functional
  aliasing (`DslContext`).
- **Fixed `sleep()` in async tests:** flag fixed sleeps instead of bounded
  polling with timeout inside the protocol driver.

## 5. Severity & Fixes

- **`CRITICAL` (blocks merge):** a test that still passes if the production fix
  is reverted, mocks away the code under test, omits coverage for a high-risk
  branch/boundary fix, or introduces non-determinism/flakiness into CI.
- **`MINOR` (non-blocking):** brittle setup duplication, vague test names,
  placeholder dummy values, or missing non-critical edge-case coverage.
- **Always give a minimal concrete fix** (e.g., show the seam to call or the
  assertion to replace), not generic advice like "improve test coverage".
- **Handoffs:** for 4-layer acceptance harness design (DSL, protocol drivers,
  aliasing, stubs), use `farley-atdd`. For a whole-suite quantitative audit
  (0–10 Farley Index), use `farley-tdd`. For Gherkin `.feature` specifications,
  use `adzic-bdd`. For a disputed correctness or refactor claim, use `prove`.
