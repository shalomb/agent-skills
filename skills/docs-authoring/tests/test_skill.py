"""The docs-authoring skill carries the doc principles the templates already enforce.

These tests read the skill as text. Each fails when its rule is removed, so a rule cannot be dropped quietly.
Run: uv run --with pytest python -m pytest skills/docs-authoring/tests -q
"""
import re
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parents[1]
SKILL = (SKILL_DIR / "SKILL.md").read_text()
SKELETONS = {p.stem: p.read_text() for p in sorted((SKILL_DIR / "skeletons").glob("*.md"))}

# Kept equal to the doc templates' tone lists (kernel.py in the dotfiles repo, checked there by doc-principles.test.ts).
HYPE_WORDS = ["seamless", "leverage", "synergy", "robust", "cutting-edge", "game-changing", "revolutionary",
              "best-in-class", "powerful", "blazing", "world-class", "awesome", "amazing"]
BASIS = ["measured", "derived", "judged"]
TEMPLATES = {"epicmap": "status", "readout": "report", "decision": "decision"}


def section(text, title):
    """The body of the `## <title>` section (up to the next `## `), or fail."""
    m = re.search(rf"^## {re.escape(title)}\b.*?$(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert m, f"section '## {title}' is missing"
    return m.group(1)


def rule(text, name):
    """The paragraph of the numbered rule whose bold lead is `name`."""
    m = re.search(rf"^\d+\.\s+\*\*{re.escape(name)}[^*]*\*\*(.*?)(?=^\d+\.\s+\*\*|\Z)", text, re.S | re.M)
    assert m, f"rule '{name}' is missing"
    return m.group(1)


def test_frontmatter_names_the_skill_and_its_version_moved_on():
    head = SKILL.split("---")[1]
    assert re.search(r"^name: docs-authoring$", head, re.M)
    assert re.search(r"^\s+version: 1\.([1-9]\d*)\.\d+$", head, re.M), "the content changed, so the version must be above 1.0"
    assert "templates" in head.lower(), "the description should say the skill also points at the templates"


# ---- the principles ----------------------------------------------------------------------------------------

def principles():
    return section(SKILL, "7. Principles the checks and templates share")


def test_cite_every_claim_not_only_figures():
    body = rule(principles(), "Cite every claim")
    assert re.search(r"number|figure", body) and re.search(r"status", body) and re.search(r"cause", body)
    assert "[^" in body and "[r1]" in body, "name both citation forms: footnote in Markdown, [rN] in a template"
    assert "judged" in body, "an uncited claim is allowed only when it says it is judged"


def test_label_whether_each_claim_is_measured_derived_or_judged():
    body = rule(principles(), "Label the basis")
    for label in BASIS:
        assert re.search(rf"\b{label}\b", body), label
    assert re.search(r"takeaway", body, re.I)
    assert re.search(r"(?i)colou?r|status light|red, amber", body), "say that colour and status lights count as judged"


def test_state_what_you_do_not_know():
    body = rule(principles(), "State what you do not know")
    assert re.search(r"(?i)do not fill|never fill|not .*guess", body)
    assert "(untested)" in body or "untested" in body


def test_mark_the_recommendation_as_the_authors_and_say_what_would_change_it():
    body = rule(principles(), "Mark your recommendation")
    assert re.search(r"(?i)your (own )?judg", body) or "judged" in body
    assert re.search(r"(?i)would change", body)
    assert re.search(r"(?i)one option", body)


def test_no_hype_and_explain_jargon_and_the_banned_words_are_listed():
    body = rule(principles(), "No hype, and explain jargon")
    for word in HYPE_WORDS:
        assert word in body, f"the banned word list must include {word}"
    assert re.search(r"(?i)first use", body) and re.search(r"\(plain meaning\)|plain meaning", body)


def test_the_skill_follows_its_own_tone_rule():
    """No hype word in the skill or its skeletons, except in the sentence that lists them."""
    listing = re.compile(r"Words the checks reject:.*?(?=Say what a thing)", re.S)   # the list wraps over lines
    for name, text in {"SKILL.md": listing.sub("", SKILL), **{f"skeletons/{k}.md": v for k, v in SKELETONS.items()}}.items():
        for word in HYPE_WORDS:
            assert not re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", text, re.I), f"{name} uses '{word}'"


# ---- the templates --------------------------------------------------------------------------------------------

def templates():
    return section(SKILL, "8. Templates for structured documents")


def test_every_template_is_named_with_when_to_use_it_and_how_it_files():
    body = templates()
    for name, purpose in TEMPLATES.items():
        row = next((l for l in body.splitlines() if l.startswith("|") and f"`{name}`" in l), None)
        assert row, f"no table row for `{name}`"
        assert f"`{purpose}`" in row, f"`{name}` files as {purpose}"
        assert len(row.split("|")) >= 5, "a row says when to use it, not only its name"


def test_the_way_to_use_a_template_matches_the_tools():
    body = templates()
    assert "doc_template" in body and "doc_publish" in body and re.search(r"template=|`template`", body)
    assert re.search(r"(?i)temp(orary)? (folder|dir)|outside (the|a) (git|repo)", body), "the input file is written outside the repo"
    assert re.search(r"(?i)brand|theme|css", body), "say that brand and theme are never part of the input"
    assert "Nothing here is approved" in body, "the gate wording is the one the kernel prints"


def test_the_skill_tells_you_when_to_prefer_a_template_to_markdown():
    assert re.search(r"(?i)prefer a template|use a template", templates())


# ---- the skeletons carry the rules into the document you start from -----------------------------------------

def test_decision_skeleton_marks_the_recommendation_as_judged_and_has_unknowns():
    text = SKELETONS["decision"]
    assert re.search(r"(?i)recommend.*\(judged\)|\(judged\).*recommend", text)
    assert re.search(r"(?i)what we do not know|unknowns", text)


def test_report_skeleton_labels_takeaways_and_lists_unknowns():
    text = SKELETONS["report"]
    assert re.search(r"\((measured|derived|judged)\)", text)
    assert re.search(r"(?i)unknowns|what we do not know", text)


def test_status_skeleton_labels_its_takeaways():
    assert re.search(r"\((measured|derived|judged)\)", SKELETONS["status"])


@pytest.mark.parametrize("name", ["decision", "deck", "report", "status", "workshop"])
def test_every_purpose_in_the_table_has_a_skeleton(name):
    assert name in SKELETONS and f"skeletons/{name}.md" in SKILL


# ---- consistency with the templates ----------------------------------------------------------------------

def test_citation_forms_do_not_contradict_the_templates():
    """Markdown cites with footnotes, templates with [rN]; the skill must give each form its own place."""
    assert "[^" in rule(principles(), "Cite every claim") and "[r1]" in rule(principles(), "Cite every claim")
    assert "[r1]" in templates() or "[rN]" in templates() or "references" in templates().lower()
