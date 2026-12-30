# Four-Layer ATDD Reference Patterns

Concrete structural patterns adapted from Dave Farley's reference repositories
(`davef77/acceptance-testing`, `davef77/ATDD-Tools`, `davef77/davesBookStore`,
`davef77/Flight-Search-ATDD`). Read this file when building or refactoring a
4-layer acceptance harness.

## Contents

1. [Directory layout & dependency boundary](#1-directory-layout--dependency-boundary)
2. [Layer 2: Params defaults & DslContext aliasing](#2-layer-2-params-defaults--dslcontext-aliasing)
3. [Layer 3: Swappable protocol drivers](#3-layer-3-swappable-protocol-drivers)
4. [Layer 3: External boundary stubs](#4-layer-3-external-boundary-stubs)
5. [Layer 3: Bounded async polling](#5-layer-3-bounded-async-polling)
6. [Optional Gherkin wrapper over the same DSL](#6-optional-gherkin-wrapper-over-the-same-dsl)

---

## 1. Directory layout & dependency boundary

Keep the layers physically distinct so imports can be checked statically:

```text
tests/acceptance/
├── specs/       # Layer 1: Test cases (or features/*.feature + thin steps)
├── dsl/         # Layer 2: Domain verbs, Params, DslContext
├── drivers/     # Layer 3: HTTP, CLI, WebDriver/Playwright protocol drivers
└── stubs/       # Layer 3: Controllable external boundary stubs
```

**Allowed imports:**
- `specs/` → `dsl/` only (never `drivers/`, `stubs/`, or production `src/`).
- `dsl/` → `drivers/` interfaces only (no raw Selenium/HTTP/SQL calls).
- `drivers/` → transport clients, `stubs/`, and public SUT interfaces.

---

## 2. Layer 2: Params defaults & DslContext aliasing

Test cases should state only the fields relevant to the rule being verified.
Use a `Params` helper with `optional(name, default)` and `mandatory(name)` so
incidental required fields are filled automatically.

```python
# Layer 1: Test case reads like a domain specification
def test_should_reject_invoice_for_denied_account(dsl):
    dsl.invoices.create_account(name="SupplierA", kyc="Denied")
    dsl.invoices.submit_invoice(account="SupplierA", amount="500")
    dsl.invoices.confirm_invoice_rejected(account="SupplierA")
```

For **functional isolation** (parallel and repeated runs against one shared SUT
without database resets), translate logical names into unique runtime IDs via a
per-test `DslContext` backed by a monotonic sequence:

```python
class DslContext:
    _seq: dict[str, int] = {}

    def __init__(self) -> None:
        self._aliases: dict[str, str] = {}
        self._reverse: dict[str, str] = {}

    def alias(self, name: str) -> str:
        if name not in self._aliases:
            n = DslContext._seq.get(name, 0) + 1
            DslContext._seq[name] = n
            unique = f"{name}-{n}"
            self._aliases[name] = unique
            self._reverse[unique] = name
        return self._aliases[name]

    def decode(self, runtime_value: str) -> str:
        return self._reverse.get(runtime_value, runtime_value)
```

- Within one test, `"SupplierA"` always resolves to `"SupplierA-1"`.
- A concurrent or repeated test gets `"SupplierA-2"` in the same running SUT.
- Always call `context.decode(...)` in assertion failure messages so developers
  see `"SupplierA"`, not `"SupplierA-47"`.

---

## 3. Layer 3: Swappable protocol drivers

Define a narrow driver interface per domain capability and bind channel-specific
implementations (CLI, HTTP API, browser UI) behind it:

```python
class BookstoreDriver(Protocol):
    def search_for_book(self, title: str) -> list[str]: ...
    def add_to_basket(self, title: str) -> None: ...
    def basket_contents(self) -> list[str]: ...
```

- **Fast feedback:** Run the full acceptance suite over an HTTP or CLI driver in
  the main acceptance stage; run a targeted subset over a browser driver when
  UI-specific behaviour matters.
- **No test backdoors:** Drivers interact only with public interfaces (HTTP
  endpoints, CLI commands, rendered UI, public message queues). Never mutate
  internal SUT tables directly to "set up" state — drive setup through the DSL.

---

## 4. Layer 3: External boundary stubs

Replace only systems **outside** your deployment boundary (payment gateways,
KYC services, third-party SaaS APIs) with a controllable stub:

1. Point the deployed SUT at the stub's URL/port via configuration (env var or
   config file — the same mechanism used for staging/prod).
2. Give the stub its own **Layer 2 DSL + Layer 3 Protocol Driver** (e.g.,
   `kyc.deny_account(alias)`).
3. Orchestrate sensible defaults in the primary DSL: e.g.,
   `invoices.create_account(...)` defaults `kyc="Approved"` and configures the
   KYC stub automatically unless the test explicitly overrides `kyc="Denied"`.
4. Pair each stub with a focused **contract test** verifying that the stub's
   request/response shape matches the real external API.

---

## 5. Layer 3: Bounded async polling

For asynchronous or eventually consistent SUTs, poll inside Layer 3 with a short
interval and hard deadline — never `time.sleep(5)` in Layer 1 or 2:

```python
def poll_until(probe, predicate, timeout_s: float = 5.0, interval_s: float = 0.05):
    deadline = time.monotonic() + timeout_s
    last = None
    while time.monotonic() < deadline:
        last = probe()
        if predicate(last):
            return last
        time.sleep(interval_s)
    raise AssertionError(f"Condition not met within {timeout_s}s; last={last!r}")
```

- Passes in milliseconds when the SUT responds quickly.
- Fails deterministically with the last observed state when broken.

---

## 6. Optional Gherkin wrapper over the same DSL

When stakeholders collaborate via Gherkin `.feature` files (`adzic-bdd`), keep
step definitions one line thick — delegating immediately to Layer 2:

```python
@given('an account "{name}" with KYC "{status}"')
def step_create_account(dsl, name, status):
    dsl.invoices.create_account(name=name, kyc=status)
```

Never put HTTP calls, selectors, or assertions directly inside step definitions.
