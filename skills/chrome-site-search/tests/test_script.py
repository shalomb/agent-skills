"""Config, import and classification logic of scripts/chrome-site-search.

Run: uv run --with pytest --with pyyaml --with websockets pytest tests/test_script.py
(The script has no .py extension, so it is loaded by path. Chrome is never contacted.)
"""
import importlib.machinery
import importlib.util
import os
from pathlib import Path

import pytest

SCRIPT = Path(os.environ.get("CHROME_SITE_SEARCH_SCRIPT") or Path(__file__).resolve().parent.parent / "scripts" / "chrome-site-search")


@pytest.fixture
def css(tmp_path, monkeypatch):
    """The script loaded fresh against an empty config, data and XDG directory."""
    monkeypatch.setenv("CHROME_SITE_SEARCH_CONFIG", str(tmp_path / "config"))
    monkeypatch.setenv("CHROME_SITE_SEARCH_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    loader = importlib.machinery.SourceFileLoader("chrome_site_search", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def write_config(css, text, name="keywords.yaml"):
    path = css.CONFIG_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def engine(keyword, url, **extra):
    return {"id": f"db:{keyword}", "keyword": keyword, "name": keyword, "url": url, "editable": True, "custom": True, **extra}


def test_a_fixed_page_url_without_a_placeholder_is_allowed(css):
    # regression: shortcuts that just open a page (no %s) made the whole config fail to load
    write_config(css, "keywords:\n  home:\n    name: Home\n    url: https://example.com/start\n")
    assert {d["keyword"]: d["url"] for d in css.desired()}["home"] == "https://example.com/start"


def test_a_private_entry_overrides_a_public_default_with_the_same_keyword(css):
    write_config(css, "keywords:\n  gh:\n    name: Mine\n    url: https://example.com/?q=%s\n")
    gh = next(d for d in css.desired() if d["keyword"] == "gh")
    assert gh["name"] == "Mine"


def test_a_public_default_never_overwrites_a_keyword_that_exists(css):
    public = {"keyword": "gh", "name": "GitHub", "url": "https://github.com/search?q=%s", "page": None,
              "source": str(css.SKILL_DIR / "keywords.yaml")}
    private = {**public, "source": str(css.CONFIG_DIR / "keywords.yaml"), "name": "Mine"}
    live = {"gh": engine("gh", "https://github.com/search?q=%s&ref=opensearch")}
    assert [a for a, *_ in css.plan([public], live)] == ["keep"]
    assert [a for a, *_ in css.plan([private], live)] == ["update"]
    assert [a for a, *_ in css.plan([public], {})] == ["add"]


def test_scope_keeps_an_or_in_where_from_escaping_its_and_filters(css):
    assert css.scope({"where": "project = A OR project = B", "order": "created DESC"}) == \
        " AND (project = A OR project = B) ORDER BY created DESC"
    assert css.scope({"where": "project = A", "status_not": ["Done"]}) == " AND project = A AND status NOT IN (Done)"
    assert css.scope({"status_not": []}) == ""


def test_import_previews_without_writing_unless_keywords_are_named(css, capsys):
    live = {"foo": engine("foo", "https://example.com/?q=%s")}
    assert css.import_keywords(live, [], False) == 0
    assert not css.IMPORT_FILE.exists()
    assert "foo" in capsys.readouterr().out


def test_import_goes_to_the_private_file_and_skips_builtins_and_declared_keywords(css):
    write_config(css, "keywords:\n  dso:\n    name: D\n    url: https://example.com/?q=%s\n")
    live = {
        "foo": engine("foo", "https://example.com/?q=%s"),
        "dso": engine("dso", "https://example.com/?q=%s"),
        "@history": engine("@history", "chrome://history/?q=%s", custom=False),
        "bing.com": engine("bing.com", "https://www.bing.com/search?q=%s", custom=False),
    }
    css.import_keywords(live, [], True)
    text = css.IMPORT_FILE.read_text()
    assert "foo:" in text and "dso:" not in text and "@history" not in text and "bing.com" not in text
    assert css.IMPORT_FILE.is_relative_to(css.CONFIG_DIR)  # never inside the skill


def test_import_merges_with_an_existing_import_file(css):
    css.import_keywords({"a": engine("a", "https://example.com/a?q=%s")}, ["a"], False)
    css.import_keywords({"a": engine("a", "https://example.com/a?q=%s"), "b": engine("b", "https://example.com/b?q=%s")}, ["b"], False)
    text = css.IMPORT_FILE.read_text()
    assert "a:" in text and "b:" in text


def test_looks_public_is_conservative(css):
    write_config(css, "defaults:\n  jira:\n    site: https://acme.atlassian.net\n")
    markers = css.private_markers()
    public = lambda url: css.looks_public(url, markers)
    assert public("https://stackoverflow.com/search?q=%s")
    assert public("https://github.com/search?q=%s")
    assert not public("https://github.com/acme/some-repo/issues")        # org marker and repo path
    assert not public("https://github.com/search?q=org%3Aexample+%s")    # org-scoped search
    assert not public("https://www.google.com/search?q=site%3Aexample.com+%s")
    assert not public("https://acme.atlassian.net/browse/%s")            # company host
    assert not public("https://intranet.example.net/search?q=%s")        # not a public host


def test_local_pii_patterns_make_a_url_private(css):
    local = css.LOCAL_PII
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text("# comment\ncodename|projectx\n")
    assert not css.looks_public("https://github.com/search?q=projectx+%s", css.private_markers())
    assert css.looks_public("https://github.com/search?q=%s", css.private_markers())
