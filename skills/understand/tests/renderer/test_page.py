"""Unit tests for understand_render.page: shared HTML shell, inline CSS, and script escaping."""

from understand_render.page import ASSETS, inline_css, inline_script, page


def test_inline_css_combines_tokens_and_report_stylesheets():
    css = inline_css()
    tokens = (ASSETS / "tokens.css").read_text(encoding="utf-8")
    report = (ASSETS / "report.css").read_text(encoding="utf-8")
    assert css == f"{tokens}\n{report}"
    assert "--md-sys-color-primary" in css


def test_inline_script_escapes_closing_script_tags():
    raw = 'const s = "</script><script>alert(1)</script>";'
    escaped = inline_script(raw)
    assert "</script" not in escaped
    assert escaped == 'const s = "<\\/script><script>alert(1)<\\/script>";'


def test_inline_script_leaves_plain_code_unchanged():
    raw = "const answer = 42;\nconsole.log(answer);"
    assert inline_script(raw) == raw


def test_page_wraps_body_with_escaped_title_inline_styles_and_scripts():
    html = page(
        title='Report <A & B> "Demo"',
        body="<main><h1>Hello</h1></main>",
        scripts="<script>const ok = true;</script>",
    )
    assert html.startswith("<!doctype html>\n")
    assert '<html lang="en">' in html
    assert '<meta charset="utf-8">' in html
    assert '<title>Report &lt;A &amp; B&gt; &quot;Demo&quot;</title>' in html
    assert f"<style>{inline_css()}</style>" in html
    assert "<main><h1>Hello</h1></main>" in html
    assert "<script>const ok = true;</script>" in html


def test_page_defaults_to_empty_scripts_and_loads_no_external_assets():
    html = page("Minimal", "<p>Body</p>")
    assert "<p>Body</p>" in html
    assert "<script" not in html
    assert "<link" not in html
