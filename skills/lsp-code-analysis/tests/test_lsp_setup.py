"""Offline tests for skills/lsp-code-analysis/scripts/lsp-setup.sh."""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "lsp-setup.sh"

UNPATCHED_LANG_PY = """\
from .pyrefly import PyreflyClient

PythonClient = PyreflyClient
CLIENTS = {
    "python": PyreflyClient,
}
"""

UNPATCHED_MANAGER_MAIN = """\
async def main():
    # shutdown previous manager
    pass
"""

UNPATCHED_OUTLINE_PY = """\
def run(file_path):
    return OutlineRequest(file_path=file_path.resolve())
"""


def make_executable(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def setup_fake_env(
    tmp_path: Path,
    *,
    lsap_head: str = "bdd8d2c1234567890",
    create_pyproject: bool = True,
    create_site_packages: bool = True,
    lsp_outline_output: str = "# class Example\n",
    lsp_outline_exit: int = 0,
) -> dict[str, Path | dict[str, str]]:
    """Build an isolated HOME, fake Mason bin, fake lsp-skill repo, and fake CLI tools."""
    home = tmp_path / "home"
    fake_bin = tmp_path / "fake_bin"
    log_dir = tmp_path / "logs"
    workdir = tmp_path / "work"
    for d in (home, fake_bin, log_dir, workdir):
        d.mkdir(parents=True, exist_ok=True)

    mason_bin = home / ".local/share/nvim/mason/bin"
    make_executable(mason_bin / "pyright-langserver", "#!/usr/bin/env bash\nexit 0\n")

    repo = home / ".cache/checkouts/github.com/lsp-client/lsp-skill"
    (repo / ".git").mkdir(parents=True)
    lsap_dir = repo / "packages/LSAP"
    lsap_dir.mkdir(parents=True)
    if create_pyproject:
        (lsap_dir / "pyproject.toml").write_text("[project]\nname = 'lsap-sdk'\n")

    lang_py = repo / "packages/lsp-client/src/lsp_client/clients/lang.py"
    lang_py.parent.mkdir(parents=True)
    lang_py.write_text(UNPATCHED_LANG_PY)

    git_log = log_dir / "git.log"
    make_executable(
        fake_bin / "git",
        f"""#!/usr/bin/env bash
printf '%s\\n' "$*" >> {str(git_log)!r}
for arg in "$@"; do
    if [[ "$arg" == "rev-parse" ]]; then
        printf '%s\\n' {lsap_head!r}
        exit 0
    fi
done
exit 0
""",
    )

    uv_log = log_dir / "uv.log"
    site = home / ".local/share/uv/tools/lsp-cli/lib/python3.13/site-packages"
    if create_site_packages:
        create_site_cmd = f"""
mkdir -p {str(site / "lsp_cli/manager")!r} {str(site / "lsp_cli/cli")!r}
if [[ ! -f {str(site / "lsp_cli/manager/__main__.py")!r} ]]; then
    cat > {str(site / "lsp_cli/manager/__main__.py")!r} <<'EOF'
{UNPATCHED_MANAGER_MAIN}EOF
fi
if [[ ! -f {str(site / "lsp_cli/cli/outline.py")!r} ]]; then
    cat > {str(site / "lsp_cli/cli/outline.py")!r} <<'EOF'
{UNPATCHED_OUTLINE_PY}EOF
fi
"""
    else:
        create_site_cmd = ""

    make_executable(
        fake_bin / "uv",
        f"""#!/usr/bin/env bash
printf '%s\\n' "$*" >> {str(uv_log)!r}
{create_site_cmd}
echo "Installed 1 executable: lsp"
""",
    )

    lsp_log = log_dir / "lsp.log"
    make_executable(
        fake_bin / "lsp",
        f"""#!/usr/bin/env bash
printf '%s\\n' "$*" >> {str(lsp_log)!r}
if [[ "${{1:-}}" == "outline" ]]; then
    printf '%s' {lsp_outline_output!r}
    exit {lsp_outline_exit}
fi
exit 0
""",
    )

    # Make sleep instant in tests
    make_executable(fake_bin / "sleep", "#!/usr/bin/env bash\nexit 0\n")

    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
    }
    return {
        "home": home,
        "repo": repo,
        "lang_py": lang_py,
        "site": site,
        "workdir": workdir,
        "git_log": git_log,
        "uv_log": uv_log,
        "lsp_log": lsp_log,
        "env": env,
    }


def run_script(env: dict[str, str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/bash", str(SCRIPT)],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_fails_when_pyright_langserver_missing(tmp_path: Path) -> None:
    empty_bin = tmp_path / "empty_bin"
    empty_bin.mkdir()
    env = {"HOME": str(tmp_path / "home"), "PATH": str(empty_bin)}
    result = run_script(env, tmp_path)
    assert result.returncode == 1
    assert "pyright-langserver not found" in result.stderr


def test_fails_when_lsp_skill_repo_missing(tmp_path: Path) -> None:
    home = tmp_path / "home"
    mason_bin = home / ".local/share/nvim/mason/bin"
    make_executable(mason_bin / "pyright-langserver", "#!/usr/bin/env bash\nexit 0\n")
    env = {**os.environ, "HOME": str(home)}
    result = run_script(env, tmp_path)
    assert result.returncode == 1
    assert "lsp-skill repo not found" in result.stderr


def test_fails_when_site_packages_missing(tmp_path: Path) -> None:
    ctx = setup_fake_env(tmp_path, create_site_packages=False)
    # Tool directory exists so `find` succeeds, but contains no site-packages subdir.
    (ctx["home"] / ".local/share/uv/tools/lsp-cli").mkdir(parents=True)
    result = run_script(ctx["env"], ctx["workdir"])
    assert result.returncode == 1
    assert "Could not find lsp-cli site-packages" in result.stderr


def test_full_install_patches_files_and_verifies_outline(tmp_path: Path) -> None:
    ctx = setup_fake_env(tmp_path, lsap_head="9999999abcdef", create_pyproject=False)
    (ctx["workdir"] / "sample.py").write_text("class Example:\n    pass\n")

    result = run_script(ctx["env"], ctx["workdir"])
    assert result.returncode == 0, result.stderr
    assert "pyright-langserver: OK" in result.stdout
    assert "lsp outline: OK" in result.stdout
    assert "Done. lsp-cli is ready." in result.stdout

    # Submodule init and LSAP checkout to bdd8d2c happened
    git_calls = ctx["git_log"].read_text()
    assert "submodule update --init packages/LSAP packages/lsp-client" in git_calls
    assert "checkout bdd8d2c" in git_calls

    # uv tool install invoked with local editable/source packages
    uv_calls = ctx["uv_log"].read_text()
    assert "tool install --python 3.13" in uv_calls
    assert "lsap-sdk @" in uv_calls
    assert "lsp-client @" in uv_calls
    assert "--force" in uv_calls

    # lang.py patched from PyreflyClient to PyrightClient
    lang_text = ctx["lang_py"].read_text()
    assert "from .pyright import PyrightClient" in lang_text
    assert "PythonClient = PyrightClient" in lang_text
    assert '"python": PyrightClient' in lang_text
    assert '"python": PyreflyClient' not in lang_text

    # manager/__main__.py patched with socket-alive guard
    manager_text = (ctx["site"] / "lsp_cli/manager/__main__.py").read_text()
    assert "is_socket_alive(MANAGER_UDS_PATH)" in manager_text
    assert "shutdown previous manager" not in manager_text

    # cli/outline.py patched from file_path= to path=
    outline_text = (ctx["site"] / "lsp_cli/cli/outline.py").read_text()
    assert "OutlineRequest(path=file_path.resolve())" in outline_text
    assert "file_path=file_path.resolve()" not in outline_text

    # config.toml created with expected defaults
    config_text = (ctx["home"] / ".config/lsp-cli/config.toml").read_text()
    assert "warmup_time = 0.0" in config_text
    assert "idle_timeout = 30" in config_text

    # lsp shutdown and outline were invoked
    lsp_calls = ctx["lsp_log"].read_text()
    assert "server shutdown" in lsp_calls
    assert "outline ./sample.py" in lsp_calls


def test_idempotent_rerun_preserves_config_and_skips_redundant_patches(tmp_path: Path) -> None:
    ctx = setup_fake_env(tmp_path, lsap_head="bdd8d2c0000000")
    config_path = ctx["home"] / ".config/lsp-cli/config.toml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text("# custom user config\nidle_timeout = 120\n")

    first = run_script(ctx["env"], ctx["workdir"])
    assert first.returncode == 0, first.stderr
    assert "lsp outline: SKIPPED" in first.stdout

    # Already on bdd8d2c so checkout should not have been called
    assert "checkout bdd8d2c" not in ctx["git_log"].read_text()

    # Re-run: lang.py should not duplicate the pyright import, and custom config stays intact
    second = run_script(ctx["env"], ctx["workdir"])
    assert second.returncode == 0, second.stderr
    assert ctx["lang_py"].read_text().count("from .pyright import PyrightClient") == 1
    assert config_path.read_text() == "# custom user config\nidle_timeout = 120\n"


def test_reports_outline_failure_without_aborting_setup(tmp_path: Path) -> None:
    ctx = setup_fake_env(
        tmp_path,
        lsp_outline_output="backend error\n",
        lsp_outline_exit=1,
    )
    (ctx["workdir"] / "app.py").write_text("x = 1\n")

    result = run_script(ctx["env"], ctx["workdir"])
    assert result.returncode == 0
    assert "lsp outline: FAILED" in result.stdout
    assert "backend error" in result.stderr
