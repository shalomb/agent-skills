"""Offline tests for skills/web-presentation/scripts/build.py."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "build.py"

SAMPLE_MD = """---
author: Example Team
status: draft
---

# Architecture Proposal

**Owner:** Platform Team
**Status:** Draft

**The ask in one sentence:** Approve the offline HTML builder for team notes.

[OPEN — confirm retention window]

## 1. Overview

Here is a summary table with an inline [GAP — missing benchmark].

| Mode | Output |
|---|---|
| doc | Single HTML page |
| deck | Slide deck |

---

Continuation slide content for section 1.

## Appendix

Additional context with a [RISK — large inline assets] marker.
"""


def _load_build_module():
    spec = importlib.util.spec_from_file_location("web_presentation_build", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_build(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_doc_mode_renders_self_contained_html(tmp_path: Path) -> None:
    src = tmp_path / "proposal.md"
    out = tmp_path / "out" / "proposal.html"
    src.write_text(SAMPLE_MD, encoding="utf-8")

    proc = _run_build(str(src), "-o", str(out), "-e", "RFC Brief")

    assert proc.returncode == 0, proc.stderr
    assert f"wrote {out}" in proc.stdout
    html_text = out.read_text(encoding="utf-8")
    assert html_text.startswith("<!doctype html>")
    assert "<title>Architecture Proposal</title>" in html_text
    assert '<p class="eyebrow">RFC Brief</p>' in html_text
    # Frontmatter stripped
    assert "author: Example Team" not in html_text
    # Meta block, lede, standalone callout, inline flag, wrapped table
    assert '<dl class="meta">' in html_text
    assert "<dt>Owner</dt><dd>Platform Team</dd>" in html_text
    assert '<p class="lede"><strong>The ask in one sentence:</strong>' in html_text
    assert '<aside class="callout"><span class="flag"><span class="flag-tag">OPEN</span>confirm retention window</span></aside>' in html_text
    assert '<span class="flag"><span class="flag-tag">GAP</span>missing benchmark</span>' in html_text
    assert '<div class="tw"><table>' in html_text
    # Numbered and plain H2s plus sidebar TOC
    assert '<span class="num">1</span><span class="htext">Overview</span>' in html_text
    assert 'class="h2-plain"><span class="htext">Appendix</span>' in html_text
    assert '<nav class="side" aria-label="Contents">' in html_text
    assert '<span class="tn">1</span><span>Overview</span>' in html_text
    assert '<span class="tn">—</span><span>Appendix</span>' in html_text
    # Horizontal rules stripped in doc mode
    assert "<hr" not in html_text


def test_deck_mode_splits_slides_and_continuations(tmp_path: Path) -> None:
    src = tmp_path / "proposal.md"
    out = tmp_path / "proposal-deck.html"
    src.write_text(SAMPLE_MD, encoding="utf-8")

    proc = _run_build(str(src), "-m", "deck", "-o", str(out), "-t", "Custom Deck Title")

    assert proc.returncode == 0, proc.stderr
    html_text = out.read_text(encoding="utf-8")
    assert "<title>Custom Deck Title</title>" in html_text
    assert '<section class="slide slide-title" id="title"' in html_text
    assert '<h1>Custom Deck Title</h1>' in html_text
    # Section 1 has an initial slide and a continuation slide split by ---
    assert '<span class="num">1</span><h2>Overview</h2>' in html_text
    assert '<span class="num">1</span> <span class="num">cont.</span><h2>Overview</h2>' in html_text
    assert "Continuation slide content for section 1." in html_text
    assert "<h2>Appendix</h2>" in html_text
    # Deck chrome & JS inlined
    assert '<main class="deck">' in html_text
    assert "document.querySelector('.deck')" in html_text


def test_custom_theme_is_inlined(tmp_path: Path) -> None:
    src = tmp_path / "note.md"
    out = tmp_path / "note.html"
    theme = tmp_path / "custom.css"
    src.write_text("# Hello\n\nBody paragraph.\n", encoding="utf-8")
    theme.write_text("/* custom-theme-marker */ body { color: #123456; }\n", encoding="utf-8")

    proc = _run_build(str(src), "-o", str(out), "--theme", str(theme))

    assert proc.returncode == 0, proc.stderr
    html_text = out.read_text(encoding="utf-8")
    assert "/* custom-theme-marker */ body { color: #123456; }" in html_text


def test_missing_source_file_exits_nonzero(tmp_path: Path) -> None:
    proc = _run_build(str(tmp_path / "missing.md"), "-o", str(tmp_path / "out.html"))
    assert proc.returncode != 0
    assert "error: no such file:" in proc.stderr


def test_deck_mode_without_h2_exits_nonzero(tmp_path: Path) -> None:
    src = tmp_path / "no_h2.md"
    src.write_text("# Only Title\n\nJust a paragraph.\n", encoding="utf-8")

    proc = _run_build(str(src), "-m", "deck", "-o", str(tmp_path / "out.html"))

    assert proc.returncode != 0
    assert "no H2 headings found" in proc.stderr


def test_missing_pandoc_reports_clear_error(tmp_path: Path) -> None:
    src = tmp_path / "note.md"
    src.write_text("# Hello\n\nText.\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PATH"}
    env["PATH"] = str(tmp_path)

    proc = _run_build(str(src), "-o", str(tmp_path / "out.html"), env=env)

    assert proc.returncode != 0
    assert "pandoc not found on PATH" in proc.stderr


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (100, 0),
        (1500, 0),
        (1501, 1),
        (2600, 1),
        (2601, 2),
    ],
)
def test_density_thresholds(length: int, expected: int) -> None:
    build = _load_build_module()
    assert build.density("<p>" + ("x" * length) + "</p>") == expected


def test_take_title_falls_back_to_untitled() -> None:
    build = _load_build_module()
    body, title = build.take_title("<p>No heading here</p>", None)
    assert body == "<p>No heading here</p>"
    assert title == "Untitled"
