#!/usr/bin/env python3
"""Shared, parameterised schema/spec downloader for the Harness skills.

Each skill keeps a thin ``bootstrap_schemas.py`` that declares its own
``SCHEMAS`` mapping (file name -> URL) and delegates here.  Downloads are
idempotent: a non-empty cached file is never fetched again unless ``force``.
"""

import sys
import urllib.request
from pathlib import Path
from typing import Callable, Mapping

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def ensure_schemas(
    schemas_dir: Path,
    schemas: Mapping[str, str],
    force: bool = False,
    fetch: Callable[[str], bytes] = _fetch,
) -> list[str]:
    """Cache every schema into ``schemas_dir``; return names that failed."""
    schemas_dir = Path(schemas_dir)
    schemas_dir.mkdir(parents=True, exist_ok=True)
    failed = []
    for filename, url in schemas.items():
        dest = schemas_dir / filename
        if not force and dest.exists() and dest.stat().st_size > 0:
            continue
        print(f"↓ Fetching {filename} from {url}...")
        try:
            data = fetch(url)
            dest.write_bytes(data)
            print(f"  ✓ {filename} cached successfully ({len(data)} bytes)")
        except Exception as e:
            failed.append(filename)
            print(f"  ⚠️ Warning: Failed to download {filename}: {e}", file=sys.stderr)
    return failed


def run_cli(
    schemas_dir: Path,
    schemas: Mapping[str, str],
    done_message: str,
    argv: list[str] | None = None,
) -> int:
    """CLI body shared by the per-skill bootstrap scripts (``--force`` supported)."""
    argv = sys.argv[1:] if argv is None else argv
    ensure_schemas(schemas_dir, schemas, force="--force" in argv)
    print(done_message)
    return 0
