---
name: harness-core
description: Shared Python library for the Harness skills, covering the 12-factor credential loader (harness_config.py) and the cached schema downloader (schema_bootstrap.py). Use when a harness-pipeline, harness-idp or harness-gitops script needs Harness credentials, profiles or cached OpenAPI/JSON schemas, or when changing that shared code. Not for running pipelines, IDP workflows or GitOps, which the harness-pipeline, harness-idp and harness-gitops skills do.
---

# Harness Core

Shared code that the sibling Harness skills import. Do not copy these files into a skill.

## Modules (read, import; do not run directly)

- `scripts/harness_config.py`: `load_harness_config()` resolves credentials as CLI arguments > environment (`HARNESS_ACCOUNT_ID`, `HARNESS_API_KEY`, `HARNESS_ORG_ID`, `HARNESS_PROJECT_ID`, `HARNESS_BASE_URL`, `HARNESS_PROFILE`) > `~/.config/harness/<profile>`. Missing account or key raises `ValueError`. Running it directly prints the resolved config with the key masked, which is a quick credentials check.
- `scripts/schema_bootstrap.py`: `ensure_schemas(schemas_dir, schemas, force=False)` downloads a `{filename: url}` mapping once and returns the names that failed; `run_cli(...)` is the shared `--force` command line.

## How a skill uses it

Each consumer skill puts the sibling directory on `sys.path` from its own scripts, resolved from `__file__`:

```python
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
from harness_config import load_harness_config
```

A skill that needs cached schemas keeps a thin `scripts/bootstrap_schemas.py` holding only its `SCHEMAS` mapping.

## Gotchas

- `harness-core` must sit next to the consumer skill under `skills/`. If you copy a consumer skill elsewhere, copy `harness-core` too.
- A bare `HARNESS_PROFILE` naming a missing file silently falls back to environment values; check `cfg.source`.

## Tests

`uv run --directory skills/harness-core pytest` runs offline tests (temporary home directory, injected fetcher).
