#!/usr/bin/env python3
"""
Bootstrap / cache Harness official JSON schemas for harness-running-pipelines.
Thin wrapper: the download logic lives in harness-core/scripts/schema_bootstrap.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
import schema_bootstrap  # noqa: E402

SCHEMA_BASE = "https://raw.githubusercontent.com/harness/harness-schema/main/v0"
SKILL_DIR = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = SKILL_DIR / "schemas"

SCHEMAS = {
    "pipeline.json": f"{SCHEMA_BASE}/pipeline.json",
    "template.json": f"{SCHEMA_BASE}/template.json",
    "trigger.json": f"{SCHEMA_BASE}/trigger.json",
}


def ensure_schemas(force: bool = False) -> list[str]:
    return schema_bootstrap.ensure_schemas(SCHEMAS_DIR, SCHEMAS, force=force)


if __name__ == "__main__":
    sys.exit(schema_bootstrap.run_cli(SCHEMAS_DIR, SCHEMAS, "✨ Schemas bootstrap complete."))
