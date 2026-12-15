#!/usr/bin/env python3
"""
Bootstrap / cache Harness IDP & Backstage official schemas for harness-managing-idp-workflows.
Thin wrapper: the download logic lives in harness-core/scripts/schema_bootstrap.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
import schema_bootstrap  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = SKILL_DIR / "schemas"

SCHEMAS = {
    "harness-entities-api.yaml": "https://raw.githubusercontent.com/api-evangelist/harness/main/openapi/harness-entities-api-openapi.yml",
    "backstage-catalog-schema.json": "https://raw.githubusercontent.com/backstage/backstage/master/packages/catalog-model/src/schema/Entity.schema.json",
}


def ensure_schemas(force: bool = False) -> list[str]:
    return schema_bootstrap.ensure_schemas(SCHEMAS_DIR, SCHEMAS, force=force)


if __name__ == "__main__":
    sys.exit(schema_bootstrap.run_cli(SCHEMAS_DIR, SCHEMAS, "✨ IDP schemas bootstrap complete."))
