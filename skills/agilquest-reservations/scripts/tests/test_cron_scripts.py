"""Offline tests for the cron shell scripts: lib_cron_preamble.sh and run_aq.sh.

Uses fake binaries on PATH and temporary directories — no real DNS lookups,
no sleeps, no Chrome, and no writes outside pytest's tmp_path.
"""

import os
import stat
import subprocess
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
LIB_CRON_PREAMBLE = SCRIPTS_DIR / "lib_cron_preamble.sh"
RUN_AQ = SCRIPTS_DIR / "run_aq.sh"


def _make_executable(path: Path, body: str) -> Path:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class TestLibCronPreamble:

    def test_shell_syntax_is_valid(self):
        proc = subprocess.run(
            ["bash", "-n", str(LIB_CRON_PREAMBLE)],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr

    def test_wait_for_network_succeeds_immediately_when_dig_resolves(self, tmp_path):
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        _make_executable(fake_bin / "dig", "#!/usr/bin/env bash\necho 203.0.113.10\n")
        _make_executable(fake_bin / "sleep", "#!/usr/bin/env bash\nexit 99\n")

        env = {**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}"}
        proc = subprocess.run(
            ["bash", "-c", f'source "{LIB_CRON_PREAMBLE}" && wait_for_network'],
            env=env,
            capture_output=True,
            text=True,
        )

        assert proc.returncode == 0, proc.stderr
        assert "Waiting for network..." in proc.stdout
        assert "Network ready after 1s" in proc.stdout

    def test_wait_for_network_retries_until_dns_resolves(self, tmp_path):
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        counter = tmp_path / "dig_attempts"
        sleeps = tmp_path / "sleeps"

        _make_executable(
            fake_bin / "dig",
            f"""#!/usr/bin/env bash
count=$(cat "{counter}" 2>/dev/null || echo 0)
count=$((count + 1))
echo "$count" > "{counter}"
if [ "$count" -ge 3 ]; then
  echo "203.0.113.10"
fi
""",
        )
        _make_executable(
            fake_bin / "sleep",
            f'#!/usr/bin/env bash\necho "$1" >> "{sleeps}"\n',
        )

        env = {**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}"}
        proc = subprocess.run(
            ["bash", "-c", f'source "{LIB_CRON_PREAMBLE}" && wait_for_network'],
            env=env,
            capture_output=True,
            text=True,
        )

        assert proc.returncode == 0, proc.stderr
        assert "Network ready after 3s" in proc.stdout
        assert sleeps.read_text().splitlines() == ["2", "2"]

    def test_warn_if_chrome_contended_low_and_high_counts(self, tmp_path):
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        env = {**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}"}

        _make_executable(fake_bin / "pgrep", "#!/usr/bin/env bash\necho 3\n")
        low = subprocess.run(
            ["bash", "-c", f'source "{LIB_CRON_PREAMBLE}" && warn_if_chrome_contended'],
            env=env,
            capture_output=True,
            text=True,
        )
        assert low.returncode == 0
        assert "Chrome process count at launch: 3" in low.stdout
        assert "NOTE (low confidence" not in low.stdout

        _make_executable(fake_bin / "pgrep", "#!/usr/bin/env bash\necho 20\n")
        high = subprocess.run(
            ["bash", "-c", f'source "{LIB_CRON_PREAMBLE}" && warn_if_chrome_contended'],
            env=env,
            capture_output=True,
            text=True,
        )
        assert high.returncode == 0
        assert "Chrome process count at launch: 20" in high.stdout
        assert "NOTE (low confidence, unconfirmed): 20 Google Chrome" in high.stdout

    def test_warn_if_chrome_contended_handles_zero_matches(self, tmp_path):
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        _make_executable(fake_bin / "pgrep", "#!/usr/bin/env bash\nexit 1\n")
        env = {**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}"}

        proc = subprocess.run(
            ["bash", "-c", f'source "{LIB_CRON_PREAMBLE}" && warn_if_chrome_contended'],
            env=env,
            capture_output=True,
            text=True,
        )

        assert proc.returncode == 0
        assert "Chrome process count at launch: 0" in proc.stdout


class TestRunAqWrapper:

    def test_shell_syntax_is_valid(self):
        proc = subprocess.run(
            ["bash", "-n", str(RUN_AQ)],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr

    def test_missing_subcommand_prints_usage_and_exits_nonzero(self):
        proc = subprocess.run(
            ["bash", str(RUN_AQ)],
            capture_output=True,
            text=True,
        )
        assert proc.returncode != 0
        assert "Usage: run_aq.sh <subcommand>" in proc.stderr

    def _prepare_sandboxed_wrapper(self, tmp_path: Path, uv_exit_code: int) -> tuple[Path, Path, Path]:
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        log_dir = tmp_path / "logs"
        uv_args_file = tmp_path / "uv_args"

        _make_executable(fake_bin / "dig", "#!/usr/bin/env bash\necho 203.0.113.10\n")
        _make_executable(fake_bin / "pgrep", "#!/usr/bin/env bash\necho 2\n")
        _make_executable(
            fake_bin / "uv",
            f"""#!/usr/bin/env bash
printf '%s\\n' "$@" > "{uv_args_file}"
echo "fake-uv ran: $*"
exit {uv_exit_code}
""",
        )

        # Copy run_aq.sh and lib_cron_preamble.sh into tmp_path so the test
        # redirects LOG_DIR and prepends fake_bin without modifying repo files.
        (tmp_path / "lib_cron_preamble.sh").write_text(LIB_CRON_PREAMBLE.read_text())
        wrapper_src = RUN_AQ.read_text()
        patched = []
        for line in wrapper_src.splitlines():
            if line.startswith("export PATH="):
                patched.append(f'export PATH="{fake_bin}:$PATH"')
            elif line.startswith("LOG_DIR="):
                patched.append(f'LOG_DIR="{log_dir}"')
            else:
                patched.append(line)
        wrapper = _make_executable(tmp_path / "run_aq.sh", "\n".join(patched) + "\n")
        return wrapper, log_dir, uv_args_file

    def test_wrapper_logs_output_forwards_args_and_exits_zero(self, tmp_path):
        wrapper, log_dir, uv_args_file = self._prepare_sandboxed_wrapper(tmp_path, uv_exit_code=0)

        proc = subprocess.run(
            ["bash", str(wrapper), "book", "--assets", "343"],
            capture_output=True,
            text=True,
        )

        assert proc.returncode == 0, proc.stderr
        assert uv_args_file.read_text().splitlines() == ["run", "aq", "book", "--assets", "343"]
        log_files = list(log_dir.glob("book-*.log"))
        assert len(log_files) == 1
        log_text = log_files[0].read_text()
        assert "Network ready after 1s" in log_text
        assert "Chrome process count at launch: 2" in log_text
        assert "fake-uv ran: run aq book --assets 343" in log_text
        assert "Exit: 0" in log_text

    def test_wrapper_preserves_nonzero_exit_and_still_logs_exit_marker(self, tmp_path):
        wrapper, log_dir, _ = self._prepare_sandboxed_wrapper(tmp_path, uv_exit_code=42)

        proc = subprocess.run(
            ["bash", str(wrapper), "ensure"],
            capture_output=True,
            text=True,
        )

        assert proc.returncode == 42
        log_files = list(log_dir.glob("ensure-*.log"))
        assert len(log_files) == 1
        assert "Exit: 42" in log_files[0].read_text()
