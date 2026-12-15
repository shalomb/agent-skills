#!/usr/bin/env python3
"""
Deletes a Harness Pipeline. A pipeline that is already gone (404) counts as success.
Follows 12-factor configuration (CLI args -> ENV -> ~/.config/harness/<profile>).

Usage:
    python3 delete_pipeline.py --pipeline <pipeline-id> [--org <org-id>] [--project <project-id>]
"""

import sys
import argparse
from pathlib import Path
import requests

# harness-core is a sibling skill; put its scripts/ on the path (see harness-core/SKILL.md)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
from harness_config import load_harness_config  # noqa: E402


def delete_pipeline(
    pipeline_id: str,
    org_id: str = None,
    project_id: str = None,
    cfg=None,
) -> bool:
    """Delete a pipeline. Returns True if deleted, False if it was already gone."""
    if cfg is None:
        cfg = load_harness_config(org_id=org_id, project_id=project_id)

    org = org_id or cfg.org_id
    project = project_id or cfg.project_id
    if not org or not project:
        raise ValueError("Both org_id and project_id are required to delete a pipeline.")

    endpoint = (
        f"{cfg.base_url}/pipeline/api/pipelines/{pipeline_id}"
        f"?accountIdentifier={cfg.account_id}&orgIdentifier={org}&projectIdentifier={project}"
    )
    resp = requests.delete(endpoint, headers=cfg.headers(), timeout=30)
    if resp.status_code == 404:
        return False
    if not resp.ok:
        raise RuntimeError(
            f"Failed to delete pipeline '{pipeline_id}' ({resp.status_code}): {resp.text}"
        )
    return True


def main():
    parser = argparse.ArgumentParser(description="Delete a Harness Pipeline")
    parser.add_argument("--pipeline", required=True, help="Pipeline Identifier")
    parser.add_argument("--org", help="Harness Org Identifier (defaults to config)")
    parser.add_argument("--project", help="Harness Project Identifier (defaults to config)")
    args = parser.parse_args()

    try:
        cfg = load_harness_config(org_id=args.org, project_id=args.project)
        if delete_pipeline(args.pipeline, org_id=args.org, project_id=args.project, cfg=cfg):
            print(f"✅ Pipeline '{args.pipeline}' deleted")
        else:
            print(f"ℹ️ Pipeline '{args.pipeline}' not found (already gone)")
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
