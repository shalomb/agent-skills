"""Offline test harness for skills/tfc-api bash scripts.

Provides fake PATH executables (`http`, `curl`, `open`, `xdg-open`,
`x-www-browser`, `git`, `sleep`) and an isolated HOME directory so all 23
scripts can be tested end-to-end without network calls, real credentials,
browser launches, or real git invocations.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"

FAKE_HTTP_SCRIPT = f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

routes_path = Path(os.environ["TFC_FAKE_ROUTES"])
log_path = Path(os.environ["TFC_FAKE_REQUESTS_LOG"])
state_path = Path(os.environ["TFC_FAKE_STATE"])

args = sys.argv[1:]
method = None
url = None
headers = {{}}
query = {{}}
items = {{}}
raw_items = {{}}

i = 0
while i < len(args):
    a = args[i]
    if a.startswith("-"):
        i += 1
        continue
    if method is None and a.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"):
        method = a.upper()
        i += 1
        continue
    if url is None and (a.startswith("http://") or a.startswith("https://")):
        url = a
        i += 1
        continue
    if "==" in a:
        k, v = a.split("==", 1)
        query[k] = v
    elif ":=" in a:
        k, v = a.split(":=", 1)
        try:
            raw_items[k] = json.loads(v)
        except Exception:
            raw_items[k] = v
    elif ":" in a and not a.startswith("http"):
        k, v = a.split(":", 1)
        headers[k.strip()] = v.strip()
    elif "=" in a:
        k, v = a.split("=", 1)
        items[k] = v
    i += 1

stdin_text = ""
if not sys.stdin.isatty():
    stdin_text = sys.stdin.read()

stdin_json = None
if stdin_text.strip():
    try:
        stdin_json = json.loads(stdin_text)
    except Exception:
        stdin_json = None

record = {{
    "method": method or "GET",
    "url": url or "",
    "headers": headers,
    "query": query,
    "items": items,
    "raw_items": raw_items,
    "stdin_text": stdin_text,
    "stdin_json": stdin_json,
    "argv": args,
}}

with log_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(record) + "\\n")

routes = json.loads(routes_path.read_text(encoding="utf-8")) if routes_path.exists() else []
state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {{}}

matched = None
matched_idx = -1
for idx, route in enumerate(routes):
    if route.get("method") and route["method"].upper() != record["method"]:
        continue
    if "url" in route and route["url"] != record["url"]:
        continue
    if "url_contains" in route and route["url_contains"] not in record["url"]:
        continue
    req_query = route.get("query")
    if req_query is not None:
        if any(record["query"].get(k) != str(v) for k, v in req_query.items()):
            continue
    matched = route
    matched_idx = idx
    break

if matched is None:
    sys.stderr.write(f"fake-http: no route matched {{record['method']}} {{record['url']}} query={{record['query']}}\\n")
    sys.exit(22)

if "sequence" in matched:
    key = str(matched_idx)
    pos = state.get(key, 0)
    seq = matched["sequence"]
    entry = seq[min(pos, len(seq) - 1)]
    state[key] = pos + 1
    state_path.write_text(json.dumps(state), encoding="utf-8")
else:
    entry = matched

exit_code = entry.get("exit_code", 0)
body = entry.get("body", "")
if isinstance(body, (dict, list)):
    sys.stdout.write(json.dumps(body))
else:
    sys.stdout.write(str(body))
sys.exit(exit_code)
"""

FAKE_BROWSER_SCRIPT = f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

log_path = Path(os.environ["TFC_FAKE_BROWSER_LOG"])
record = {{"command": Path(sys.argv[0]).name, "args": sys.argv[1:]}}
with log_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(record) + "\\n")
"""

FAKE_GIT_SCRIPT = f"""#!{sys.executable}
import os
import sys

args = sys.argv[1:]
if args == ["remote", "get-url", "origin"]:
    origin = os.environ.get("TFC_FAKE_GIT_ORIGIN", "")
    if origin:
        print(origin)
        sys.exit(0)
    sys.exit(128)
sys.stderr.write(f"fake-git: unexpected args: {{args}}\\n")
sys.exit(1)
"""

FAKE_SLEEP_SCRIPT = f"""#!{sys.executable}
import os
import sys
from pathlib import Path

log_path = Path(os.environ["TFC_FAKE_SLEEP_LOG"])
with log_path.open("a", encoding="utf-8") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\\n")
"""


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class TfcTestEnv:
    """Isolated execution environment for tfc-api scripts."""

    def __init__(self, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.bin_dir = tmp_path / "bin"
        self.bin_dir.mkdir()
        self.home_dir = tmp_path / "home"
        self.home_dir.mkdir()
        self.work_dir = tmp_path / "work"
        self.work_dir.mkdir()

        self.routes_path = tmp_path / "routes.json"
        self.requests_log = tmp_path / "requests.jsonl"
        self.state_path = tmp_path / "state.json"
        self.browser_log = tmp_path / "browser.jsonl"
        self.sleep_log = tmp_path / "sleep.log"

        _write_executable(self.bin_dir / "http", FAKE_HTTP_SCRIPT)
        _write_executable(self.bin_dir / "curl", FAKE_HTTP_SCRIPT)
        for browser_cmd in ("x-www-browser", "open", "xdg-open"):
            _write_executable(self.bin_dir / browser_cmd, FAKE_BROWSER_SCRIPT)
        _write_executable(self.bin_dir / "git", FAKE_GIT_SCRIPT)
        _write_executable(self.bin_dir / "sleep", FAKE_SLEEP_SCRIPT)

        self.set_routes([])

    def set_routes(self, routes: list[dict[str, Any]]) -> None:
        self.routes_path.write_text(json.dumps(routes), encoding="utf-8")
        if self.state_path.exists():
            self.state_path.unlink()

    def write_credentials(self, token: str | None) -> Path:
        creds_dir = self.home_dir / ".terraform.d"
        creds_dir.mkdir(parents=True, exist_ok=True)
        creds_file = creds_dir / "credentials.tfrc.json"
        payload = {"credentials": {"app.terraform.io": {"token": token}}}
        creds_file.write_text(json.dumps(payload), encoding="utf-8")
        return creds_file

    def build_env(self, overrides: dict[str, str | None] | None = None) -> dict[str, str]:
        env = os.environ.copy()
        env["PATH"] = f"{self.bin_dir}:{env.get('PATH', '')}"
        env["HOME"] = str(self.home_dir)
        env["TFC_TOKEN"] = "test-token-example"
        env["TFC_FAKE_ROUTES"] = str(self.routes_path)
        env["TFC_FAKE_REQUESTS_LOG"] = str(self.requests_log)
        env["TFC_FAKE_STATE"] = str(self.state_path)
        env["TFC_FAKE_BROWSER_LOG"] = str(self.browser_log)
        env["TFC_FAKE_SLEEP_LOG"] = str(self.sleep_log)
        if overrides:
            for k, v in overrides.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = v
        return env

    def run_script(
        self,
        script_name: str,
        *args: str,
        env_overrides: dict[str, str | None] | None = None,
        cwd: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        script_path = SCRIPTS_DIR / script_name
        assert script_path.is_file(), f"Missing script: {script_path}"
        return subprocess.run(
            ["bash", str(script_path), *args],
            cwd=str(cwd or self.work_dir),
            env=self.build_env(env_overrides),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=15,
        )

    def run_bash(
        self,
        command: str,
        env_overrides: dict[str, str | None] | None = None,
        cwd: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", "-c", command],
            cwd=str(cwd or self.work_dir),
            env=self.build_env(env_overrides),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=15,
        )

    def requests(self) -> list[dict[str, Any]]:
        if not self.requests_log.exists():
            return []
        return [
            json.loads(line)
            for line in self.requests_log.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def browser_calls(self) -> list[dict[str, Any]]:
        if not self.browser_log.exists():
            return []
        return [
            json.loads(line)
            for line in self.browser_log.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def sleeps(self) -> list[str]:
        if not self.sleep_log.exists():
            return []
        return [
            line.strip()
            for line in self.sleep_log.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]


@pytest.fixture()
def tfc_env(tmp_path: Path) -> TfcTestEnv:
    return TfcTestEnv(tmp_path)
