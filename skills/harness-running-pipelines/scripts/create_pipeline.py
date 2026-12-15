#!/usr/bin/env python3
"""
Creates (POST) or updates (PUT) an inline Harness Pipeline from a YAML file.
Follows 12-factor configuration (CLI args -> ENV -> ~/.config/harness/<profile>).

Usage:
    python3 create_pipeline.py --file pipeline.yaml [--update] [--org <org-id>] [--project <project-id>]
"""

import sys
import argparse
from pathlib import Path
import requests
import yaml

# harness-core is a sibling skill; put its scripts/ on the path (see harness-core/SKILL.md)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
from harness_config import load_harness_config  # noqa: E402


def pipeline_identifier(yaml_text: str) -> str:
    doc = yaml.safe_load(yaml_text) or {}
    ident = (doc.get("pipeline") or {}).get("identifier") if isinstance(doc, dict) else None
    if not ident:
        raise ValueError("Pipeline YAML has no pipeline.identifier.")
    return ident


def create_pipeline(
    yaml_text: str,
    org_id: str = None,
    project_id: str = None,
    update: bool = False,
    cfg=None,
) -> str:
    """Create (or update) a pipeline and return its identifier."""
    if cfg is None:
        cfg = load_harness_config(org_id=org_id, project_id=project_id)

    org = org_id or cfg.org_id
    project = project_id or cfg.project_id
    if not org or not project:
        raise ValueError("Both org_id and project_id are required to create a pipeline.")

    ident = pipeline_identifier(yaml_text)
    base = f"{cfg.base_url}/pipeline/api/pipelines/v2"
    query = f"accountIdentifier={cfg.account_id}&orgIdentifier={org}&projectIdentifier={project}"
    headers = {**cfg.headers(), "Content-Type": "application/yaml"}
    body = yaml_text.encode("utf-8")

    if update:
        resp = requests.put(f"{base}/{ident}?{query}", data=body, headers=headers, timeout=30)
    else:
        resp = requests.post(f"{base}?{query}", data=body, headers=headers, timeout=30)
    if not resp.ok:
        verb = "update" if update else "create"
        raise RuntimeError(f"Failed to {verb} pipeline '{ident}' ({resp.status_code}): {resp.text}")
    return ident


def main():
    parser = argparse.ArgumentParser(description="Create or update a Harness Pipeline from YAML")
    parser.add_argument("--file", required=True, help="Pipeline YAML file")
    parser.add_argument("--update", action="store_true", help="Update an existing pipeline (PUT) instead of creating")
    parser.add_argument("--org", help="Harness Org Identifier (defaults to config)")
    parser.add_argument("--project", help="Harness Project Identifier (defaults to config)")
    args = parser.parse_args()

    try:
        cfg = load_harness_config(org_id=args.org, project_id=args.project)
        text = Path(args.file).read_text(encoding="utf-8")
        ident = create_pipeline(text, org_id=args.org, project_id=args.project,
                                update=args.update, cfg=cfg)
        print(ident)
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
