"""Offline tests for skills/web-to-markdown/scripts/to-markdown.mjs."""

from __future__ import annotations

import os
from pathlib import Path
import stat
import subprocess
import sys

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "to-markdown.mjs"


def _write_executable(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _make_fake_bin(tmp_path: Path, *, uvx_script: str | None = None, pi_script: str | None = None) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    tmp_dir = tmp_path / "tmp"
    tmp_dir.mkdir(exist_ok=True)

    default_uvx = f"""#!{sys.executable}
import html, pathlib, re, sys

args = sys.argv[1:]
if len(args) < 4 or args[:3] != ["--from", "markitdown[pdf]", "markitdown"]:
    sys.stderr.write(f"unexpected uvx args: {{args}}\\n")
    sys.exit(2)

target = args[3]
if target.startswith(("http://", "https://")):
    sys.stdout.write(f"# Fetched {{target}}\\n\\nOffline stub content.\\n")
    sys.exit(0)

text = pathlib.Path(target).read_text(encoding="utf-8")
text = re.sub(r"<h1[^>]*>(.*?)</h1>", lambda m: f"# {{m.group(1).strip()}}\\n\\n", text, flags=re.S | re.I)
text = re.sub(r"<p[^>]*>(.*?)</p>", lambda m: f"{{m.group(1).strip()}}\\n\\n", text, flags=re.S | re.I)
text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip() + "\\n"
sys.stdout.write(text)
"""
    _write_executable(bin_dir / "uvx", uvx_script or default_uvx)

    if pi_script is not None:
        _write_executable(bin_dir / "pi", pi_script)

    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["TMPDIR"] = str(tmp_dir)
    return env


def _run_node(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_usage_error_with_no_args() -> None:
    proc = _run_node()
    assert proc.returncode == 1
    assert "Usage: node to-markdown.mjs" in proc.stderr


def test_unknown_flag_exits_nonzero() -> None:
    proc = _run_node("doc.html", "--unknown-flag")
    assert proc.returncode == 1
    assert "Unknown flag: --unknown-flag" in proc.stderr
    assert "Usage: node to-markdown.mjs" in proc.stderr


def test_missing_flag_values_exit_nonzero() -> None:
    p_out = _run_node("doc.html", "--out")
    assert p_out.returncode == 1
    assert "Expected a value after --out" in p_out.stderr

    p_out_flag = _run_node("doc.html", "--out", "--tmp")
    assert p_out_flag.returncode == 1
    assert "Expected a value after --out" in p_out_flag.stderr

    p_prompt = _run_node("doc.html", "--prompt")
    assert p_prompt.returncode == 1
    assert "Expected a value after --prompt" in p_prompt.stderr


def test_unexpected_extra_positional_arg_without_summary_fails() -> None:
    proc = _run_node("first.html", "second.html")
    assert proc.returncode == 1
    assert "Unexpected argument: second.html" in proc.stderr


def test_missing_local_file_fails_before_invoking_uvx(tmp_path: Path) -> None:
    env = _make_fake_bin(tmp_path)
    missing = tmp_path / "does-not-exist.html"

    proc = _run_node(str(missing), env=env)

    assert proc.returncode == 1
    assert f"File not found: {missing}" in proc.stderr


def test_local_html_conversion_to_stdout_and_out_file(tmp_path: Path) -> None:
    env = _make_fake_bin(tmp_path)
    src = tmp_path / "page.html"
    out_file = tmp_path / "converted.md"
    src.write_text("<html><body><h1>Example Spec</h1><p>Works offline.</p></body></html>", encoding="utf-8")

    proc = _run_node(str(src), "--out", str(out_file), env=env)

    assert proc.returncode == 0, proc.stderr
    assert "# Example Spec" in proc.stdout
    assert "Works offline." in proc.stdout
    assert out_file.read_text(encoding="utf-8") == proc.stdout


def test_tmp_flag_writes_temp_file_and_prints_only_path(tmp_path: Path) -> None:
    env = _make_fake_bin(tmp_path)
    src = tmp_path / "notes.txt"
    src.write_text("Plain text document.", encoding="utf-8")

    proc = _run_node(str(src), "--tmp", env=env)

    assert proc.returncode == 0, proc.stderr
    md_path = Path(proc.stdout.strip())
    assert md_path.is_file()
    assert md_path.parent == tmp_path / "tmp" / "pi-summarize-out"
    assert md_path.name.startswith("notes.txt-")
    assert md_path.suffix == ".md"
    assert "Plain text document." in md_path.read_text(encoding="utf-8")


def test_url_input_passes_through_without_local_existence_check(tmp_path: Path) -> None:
    env = _make_fake_bin(tmp_path)

    proc = _run_node("https://example.com/docs/guide.html", "--tmp", env=env)

    assert proc.returncode == 0, proc.stderr
    md_path = Path(proc.stdout.strip())
    assert md_path.is_file()
    assert md_path.name.startswith("guide.html-")
    assert "# Fetched https://example.com/docs/guide.html" in md_path.read_text(encoding="utf-8")


def test_summary_invokes_pi_with_custom_prompt_and_prints_hint(tmp_path: Path) -> None:
    captured_prompt = tmp_path / "captured_prompt.txt"
    fake_pi = f"""#!{sys.executable}
import pathlib, sys

args = sys.argv[1:]
p_idx = args.index("-p")
pathlib.Path({str(captured_prompt)!r}).write_text(args[p_idx + 1], encoding="utf-8")
sys.stdout.write("Executive summary from fake pi.\\n")
"""
    env = _make_fake_bin(tmp_path, pi_script=fake_pi)
    src = tmp_path / "policy.html"
    src.write_text("<h1>Security Policy</h1><p>Rotate tokens every 30 days.</p>", encoding="utf-8")

    proc = _run_node(str(src), "--summary", "Focus on token rotation", env=env)

    assert proc.returncode == 0, proc.stderr
    assert "Executive summary from fake pi." in proc.stdout
    assert "[Hint: Full document Markdown saved to:" in proc.stdout
    prompt_text = captured_prompt.read_text(encoding="utf-8")
    assert "Focus on token rotation" in prompt_text
    assert "Rotate tokens every 30 days." in prompt_text


def test_summary_truncates_large_markdown_input(tmp_path: Path) -> None:
    captured_prompt = tmp_path / "large_prompt.txt"
    fake_uvx = f"""#!{sys.executable}
import sys
sys.stdout.write("HEAD-" + ("A" * 150_000) + "-TAIL")
"""
    fake_pi = f"""#!{sys.executable}
import pathlib, sys
args = sys.argv[1:]
pathlib.Path({str(captured_prompt)!r}).write_text(args[args.index("-p") + 1], encoding="utf-8")
sys.stdout.write("Truncated summary ok.\\n")
"""
    env = _make_fake_bin(tmp_path, uvx_script=fake_uvx, pi_script=fake_pi)
    src = tmp_path / "big.txt"
    src.write_text("placeholder", encoding="utf-8")

    proc = _run_node(str(src), "--summary", "--prompt", "Extract key points", env=env)

    assert proc.returncode == 0, proc.stderr
    assert "Truncated summary ok." in proc.stdout
    prompt_text = captured_prompt.read_text(encoding="utf-8")
    assert "Extract key points" in prompt_text
    assert "[...TRUNCATED 20010 chars...]" in prompt_text
    assert "Note: Input was truncated due to size." in prompt_text
    assert "HEAD-" in prompt_text
    assert "-TAIL" in prompt_text


def test_markitdown_failure_propagates_stderr(tmp_path: Path) -> None:
    failing_uvx = f"""#!{sys.executable}
import sys
sys.stderr.write("unsupported format\\n")
sys.exit(3)
"""
    env = _make_fake_bin(tmp_path, uvx_script=failing_uvx)
    src = tmp_path / "broken.bin"
    src.write_text("raw", encoding="utf-8")

    proc = _run_node(str(src), env=env)

    assert proc.returncode == 1
    assert f"markitdown failed for {src}" in proc.stderr
    assert "unsupported format" in proc.stderr


def test_pi_failure_propagates_stderr(tmp_path: Path) -> None:
    failing_pi = f"""#!{sys.executable}
import sys
sys.stderr.write("pi auth error\\n")
sys.exit(2)
"""
    env = _make_fake_bin(tmp_path, pi_script=failing_pi)
    src = tmp_path / "doc.html"
    src.write_text("<h1>Doc</h1><p>Content.</p>", encoding="utf-8")

    proc = _run_node(str(src), "--summary", env=env)

    assert proc.returncode == 1
    assert "pi failed" in proc.stderr
    assert "pi auth error" in proc.stderr
