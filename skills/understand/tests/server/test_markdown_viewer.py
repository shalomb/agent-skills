"""Markdown under /r/ is shown through a static viewer page (ADR 0004).

nginx rewrites `*.md` to `viewer.html` unless `?raw=1` asks for the file itself.
No process other than nginx is involved.
"""

# pyright: reportMissingImports=false
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from conftest import ASSETS_DIR  # type: ignore
from nginx_harness import RunningNginx  # type: ignore
from report_server.nginx_conf import render_nginx_conf  # type: ignore

PERMITTED = "127.10.0.5"
NOTE = "/r/handoffs/repo/20261108-ui-gate.md"


@pytest.fixture
def note(fake_home: Path) -> Path:
    path = fake_home / ".cache" / "agent-skills" / "handoffs" / "repo" / "20261108-ui-gate.md"
    path.parent.mkdir(parents=True)
    path.write_text("---\ntype: handoff\n---\n\n# Hand-off\n")
    return path


class TestConfig:
    def test_without_a_viewer_root_markdown_stays_plain(self, server_params):
        conf = render_nginx_conf(replace(server_params, viewer_root=None))
        assert "/viewer/" not in conf and "viewer.html" not in conf

    def test_with_a_viewer_root_it_adds_a_viewer_location_and_md_rule(self, server_params):
        conf = render_nginx_conf(server_params)
        assert "location /viewer/" in conf
        assert "viewer.html" in conf
        assert "$arg_raw" in conf


class TestViewer:
    def test_a_markdown_note_answers_with_the_viewer_page(self, nginx, note):
        reply = nginx.get(NOTE, source=PERMITTED)
        assert reply.status == 200
        assert b"md-viewer" in reply.body
        assert b"# Hand-off" not in reply.body

    def test_raw_returns_the_file_itself(self, nginx, note):
        reply = nginx.get(NOTE + "?raw=1", source=PERMITTED)
        assert (reply.status, reply.body) == (200, note.read_bytes())

    def test_a_missing_note_is_not_found_not_a_viewer(self, nginx, note):
        assert nginx.get("/r/handoffs/repo/nope.md", source=PERMITTED).status == 404

    def test_a_note_in_a_dot_directory_is_not_found(self, nginx, fake_home):
        hidden = fake_home / ".cache" / "agent-skills" / ".hidden" / "n.md"
        hidden.write_text("secret")
        assert nginx.get("/r/.hidden/n.md", source=PERMITTED).status == 404
        assert nginx.get("/r/.hidden/n.md?raw=1", source=PERMITTED).status == 404

    def test_source_files_are_not_rewritten(self, nginx):
        reply = nginx.get("/src/shalomb/repo/README.md", source=PERMITTED)
        assert reply.body == b"# repo\n"

    def test_the_viewer_assets_are_served(self, nginx):
        for name in ("viewer.html", "md-viewer.js", "report.css", "vendor/marked.umd.js", "vendor/purify.min.js"):
            assert nginx.get(f"/viewer/{name}", source=PERMITTED).status == 200, name

    def test_the_viewer_root_does_not_leak_siblings(self, nginx):
        assert nginx.get("/viewer/../scripts/render.py", source=PERMITTED).status == 404
        assert nginx.get("/viewer/%2e%2e/pyproject.toml", source=PERMITTED).status == 404


class TestSystemSnippet:
    def test_the_viewer_subcommand_prints_the_same_locations(self, fake_home, capsys):
        from report_server_system.cli import main  # type: ignore

        assert main(["viewer"], env={"HOME": str(fake_home)}) == 0
        out = capsys.readouterr().out
        assert "location /viewer/" in out and "$arg_raw" in out and "viewer.html" in out


def _to_html(markdown: str) -> str:
    """Run the viewer's Markdown step in Node, with the vendored marked and no DOM."""
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = (
        "const vm=require('vm'),fs=require('fs');"
        "const ctx={};ctx.globalThis=ctx;vm.createContext(ctx);"
        f"vm.runInContext(fs.readFileSync({json.dumps(str(ASSETS_DIR / 'vendor' / 'marked.umd.js'))},'utf8'),ctx);"
        f"vm.runInContext(fs.readFileSync({json.dumps(str(ASSETS_DIR / 'md-viewer.js'))},'utf8'),ctx);"
        "process.stdout.write(ctx.MdViewer.toHtml(fs.readFileSync(0,'utf8')));"
    )
    done = subprocess.run([node, "-e", script], input=markdown, capture_output=True, text=True, timeout=30, check=True)
    return done.stdout


class TestMermaid:
    def test_a_mermaid_fence_becomes_a_diagram_block_with_its_source_escaped(self):
        html = _to_html("```mermaid\ngraph TD\n  A-->B\n```\n")
        assert '<pre class="mermaid">graph TD\n  A--&gt;B\n</pre>' in html

    def test_other_fences_stay_code(self):
        html = _to_html("```python\nx = 1\n```\n")
        assert 'class="mermaid"' not in html
        assert '<code class="language-python">' in html

    def test_gfm_tables_still_render(self):
        assert "<table>" in _to_html("| a | b |\n|---|---|\n| 1 | 2 |\n")

    def test_mermaid_is_vendored_for_the_viewer_to_load(self):
        assert (ASSETS_DIR / "vendor" / "mermaid.min.js").is_file()
        assert b"/viewer/vendor/mermaid.min.js" in (ASSETS_DIR / "md-viewer.js").read_bytes()
