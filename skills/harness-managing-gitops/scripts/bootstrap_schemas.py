#!/usr/bin/env python3
"""
Bootstrap / cache Harness GitOps official OpenAPI specs for harness-managing-gitops.
Thin wrapper: the download logic lives in harness-core/scripts/schema_bootstrap.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
import schema_bootstrap  # noqa: E402

SPEC_BASE = "https://raw.githubusercontent.com/api-evangelist/harness/main/openapi"
SKILL_DIR = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = SKILL_DIR / "schemas"

SCHEMAS = {
    "harness-applications-api.yaml": f"{SPEC_BASE}/harness-applications-api-openapi.yml",
    "harness-agents-api.yaml": f"{SPEC_BASE}/harness-agents-api-openapi.yml",
}


def ensure_schemas(force: bool = False) -> list[str]:
    return schema_bootstrap.ensure_schemas(SCHEMAS_DIR, SCHEMAS, force=force)


if __name__ == "__main__":
    sys.exit(schema_bootstrap.run_cli(SCHEMAS_DIR, SCHEMAS, "✨ GitOps schemas bootstrap complete."))
