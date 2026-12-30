"""Offline tests for skills/signal-cli/scripts/sig."""
from __future__ import annotations

import json
import os
import stat
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "sig"


def make_executable(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def setup_fake_signal(
    tmp_path: Path,
    *,
    accounts: list[str] | None = None,
    groups: list[dict[str, str]] | None = None,
    daemon_running: bool = False,
    extra_env: dict[str, str] | None = None,
) -> tuple[dict[str, str], Path]:
    """Create fake signal-cli and pgrep on PATH and return (env, call_log_path)."""
    fake_bin = tmp_path / "fake_bin"
    fake_bin.mkdir(parents=True, exist_ok=True)
    log_file = tmp_path / "signal-cli.log"

    if accounts is None:
        accounts = ["+15550001111"]
    if groups is None:
        groups = [
            {"name": "Ops Alerts", "id": "grp-ops-123"},
            {"name": "Family", "id": "grp-fam-456"},
        ]

    accounts_out = "\n".join(f"Number: {a}" for a in accounts)
    groups_json = json.dumps(groups)

    make_executable(
        fake_bin / "signal-cli",
        f"""#!/usr/bin/env bash
printf '%s\\n' "$*" >> {str(log_file)!r}
for arg in "$@"; do
    case "$arg" in
        listAccounts)
            printf '%s\\n' {accounts_out!r}
            exit 0
            ;;
        listGroups)
            printf '%s\\n' {groups_json!r}
            exit 0
            ;;
        receive)
            printf '{{"envelope":{{"source":"+15550009999"}}}}\\n'
            exit 0
            ;;
    esac
done
exit 0
""",
    )

    pgrep_exit = 0 if daemon_running else 1
    make_executable(fake_bin / "pgrep", f"#!/usr/bin/env bash\nexit {pgrep_exit}\n")

    env = {
        **os.environ,
        "PATH": f"{fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
    }
    env.pop("SIGNAL_ACCOUNT", None)
    env.pop("SIG_DRY_RUN", None)
    if extra_env:
        env.update(extra_env)
    return env, log_file


def run_sig(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/bash", str(SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )


def test_fails_when_signal_cli_not_on_path(tmp_path: Path) -> None:
    empty_bin = tmp_path / "empty_bin"
    empty_bin.mkdir()
    result = run_sig(["account"], {"PATH": str(empty_bin)})
    assert result.returncode == 1
    assert "signal-cli not found" in result.stderr


def test_unknown_command_prints_usage(tmp_path: Path) -> None:
    env, _ = setup_fake_signal(tmp_path)
    result = run_sig(["bogus"], env)
    assert result.returncode == 1
    assert "usage: sig self|send|group|groups|receive|account" in result.stderr


def test_account_resolution_from_env_and_list_accounts(tmp_path: Path) -> None:
    env, log_file = setup_fake_signal(tmp_path, accounts=["+15550001111"])
    r1 = run_sig(["account"], env)
    assert r1.returncode == 0
    assert r1.stdout.strip() == "+15550001111"
    assert "listAccounts" in log_file.read_text()

    env_override, log_file2 = setup_fake_signal(
        tmp_path / "override",
        accounts=["+15550001111", "+15550002222"],
        extra_env={"SIGNAL_ACCOUNT": "+15559990000"},
    )
    r2 = run_sig(["account"], env_override)
    assert r2.returncode == 0
    assert r2.stdout.strip() == "+15559990000"
    assert not log_file2.exists()


def test_account_errors_when_none_or_multiple(tmp_path: Path) -> None:
    env_none, _ = setup_fake_signal(tmp_path / "none", accounts=[])
    r_none = run_sig(["account"], env_none)
    assert r_none.returncode == 1
    assert "no accounts registered" in r_none.stderr

    env_many, _ = setup_fake_signal(
        tmp_path / "many", accounts=["+15550001111", "+15550002222"]
    )
    r_many = run_sig(["account"], env_many)
    assert r_many.returncode == 1
    assert "several accounts; set SIGNAL_ACCOUNT" in r_many.stderr


def test_self_sends_note_to_self_and_supports_dry_run(tmp_path: Path) -> None:
    env, log_file = setup_fake_signal(tmp_path)
    r = run_sig(["self", "hello", "world"], env)
    assert r.returncode == 0
    assert "-a +15550001111 send --note-to-self -m hello world" in log_file.read_text()

    env_dry, log_dry = setup_fake_signal(
        tmp_path / "dry", extra_env={"SIGNAL_ACCOUNT": "+15550001111", "SIG_DRY_RUN": "1"}
    )
    r_dry = run_sig(["self", "ping"], env_dry)
    assert r_dry.returncode == 0
    assert "signal-cli -a +15550001111 send --note-to-self -m ping" in r_dry.stdout
    assert not log_dry.exists()

    r_missing = run_sig(["self"], env)
    assert r_missing.returncode == 1
    assert "usage: sig self <message>" in r_missing.stderr


def test_send_validates_e164_and_dispatches(tmp_path: Path) -> None:
    env, log_file = setup_fake_signal(tmp_path, extra_env={"SIGNAL_ACCOUNT": "+15550001111"})

    r_ok = run_sig(["send", "+15550002222", "deploy", "done"], env)
    assert r_ok.returncode == 0
    assert "-a +15550001111 send -m deploy done +15550002222" in log_file.read_text()

    r_bad = run_sig(["send", "5550002222", "missing plus"], env)
    assert r_bad.returncode == 1
    assert "recipient must be E.164" in r_bad.stderr

    r_short = run_sig(["send", "+15550002222"], env)
    assert r_short.returncode == 1
    assert "usage: sig send <+number> <message>" in r_short.stderr


def test_groups_and_group_send_resolution(tmp_path: Path) -> None:
    env, log_file = setup_fake_signal(tmp_path, extra_env={"SIGNAL_ACCOUNT": "+15550001111"})

    r_list = run_sig(["groups"], env)
    assert r_list.returncode == 0
    assert r_list.stdout.splitlines() == [
        "Ops Alerts\tgrp-ops-123",
        "Family\tgrp-fam-456",
    ]

    r_send = run_sig(["group", "Ops Alerts", "build green"], env)
    assert r_send.returncode == 0
    assert "-a +15550001111 send -g grp-ops-123 -m build green" in log_file.read_text()

    r_missing = run_sig(["group", "Nonexistent", "hi"], env)
    assert r_missing.returncode == 1
    assert "no group named 'Nonexistent'" in r_missing.stderr

    r_usage = run_sig(["group", "Ops Alerts"], env)
    assert r_usage.returncode == 1
    assert "usage: sig group <exact name> <message>" in r_usage.stderr

    env_dup, _ = setup_fake_signal(
        tmp_path / "dup",
        groups=[{"name": "Dup", "id": "id-1"}, {"name": "Dup", "id": "id-2"}],
        extra_env={"SIGNAL_ACCOUNT": "+15550001111"},
    )
    r_dup = run_sig(["group", "Dup", "hi"], env_dup)
    assert r_dup.returncode == 1
    assert "several groups named 'Dup'" in r_dup.stderr


def test_receive_default_timeout_custom_timeout_and_daemon_guard(tmp_path: Path) -> None:
    env, log_file = setup_fake_signal(
        tmp_path, daemon_running=False, extra_env={"SIGNAL_ACCOUNT": "+15550001111"}
    )

    r_default = run_sig(["receive"], env)
    assert r_default.returncode == 0
    assert "-a +15550001111 -o json receive -t 5 --ignore-attachments" in log_file.read_text()
    assert '"envelope"' in r_default.stdout

    r_custom = run_sig(["receive", "12"], env)
    assert r_custom.returncode == 0
    assert "-a +15550001111 -o json receive -t 12 --ignore-attachments" in log_file.read_text()

    env_daemon, _ = setup_fake_signal(
        tmp_path / "daemon", daemon_running=True, extra_env={"SIGNAL_ACCOUNT": "+15550001111"}
    )
    r_daemon = run_sig(["receive"], env_daemon)
    assert r_daemon.returncode == 1
    assert "daemon owns this account" in r_daemon.stderr
