"""Tests for office/helpers/merge_runs.py and office/helpers/simplify_redlines.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers.merge_runs import merge_runs
from helpers.simplify_redlines import (
    get_tracked_change_authors,
    infer_author,
    simplify_redlines,
)
from conftest import W_NS, build_minimal_docx_dir, zip_dir


def _write_doc(root: Path, body_xml: str) -> Path:
    word_dir = root / "word"
    word_dir.mkdir(parents=True, exist_ok=True)
    doc = word_dir / "document.xml"
    doc.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<w:document xmlns:w="{W_NS}"><w:body>{body_xml}</w:body></w:document>',
        encoding="utf-8",
    )
    return doc


class TestMergeRuns:
    def test_missing_document_returns_error(self, tmp_path: Path) -> None:
        count, msg = merge_runs(str(tmp_path))
        assert count == 0
        assert "Error:" in msg

    def test_merges_identical_runs_removes_prooferr_and_rsid(self, tmp_path: Path) -> None:
        doc = _write_doc(
            tmp_path,
            "<w:p>"
            '<w:r w:rsidR="001A2B3C"><w:rPr><w:b/></w:rPr><w:t>Hel</w:t></w:r>'
            '<w:proofErr w:type="spellStart"/>'
            '<w:r w:rsidRPr="00998877"><w:rPr><w:b/></w:rPr><w:t>lo </w:t></w:r>'
            '<w:r><w:rPr><w:i/></w:rPr><w:t>world</w:t></w:r>'
            "</w:p>",
        )

        count, msg = merge_runs(str(tmp_path))
        assert count == 1
        assert "Merged 1 runs" in msg

        result = doc.read_text(encoding="utf-8")
        assert "proofErr" not in result
        assert "rsid" not in result
        assert 'xml:space="preserve">Hello </w:t>' in result
        assert "<w:t>world</w:t>" in result

    def test_merges_unformatted_runs_without_rpr(self, tmp_path: Path) -> None:
        doc = _write_doc(
            tmp_path,
            "<w:p>"
            "<w:r><w:t>foo</w:t></w:r>"
            "<w:r><w:t>bar</w:t></w:r>"
            "<w:r><w:t>baz</w:t></w:r>"
            "</w:p>",
        )

        count, _ = merge_runs(str(tmp_path))
        assert count == 2
        assert "<w:t>foobarbaz</w:t>" in doc.read_text(encoding="utf-8")

    def test_malformed_xml_returns_error(self, tmp_path: Path) -> None:
        word_dir = tmp_path / "word"
        word_dir.mkdir(parents=True)
        (word_dir / "document.xml").write_text("<w:document><unclosed>", encoding="utf-8")

        count, msg = merge_runs(str(tmp_path))
        assert count == 0
        assert msg.startswith("Error:")


class TestSimplifyRedlines:
    def test_missing_document_returns_error(self, tmp_path: Path) -> None:
        count, msg = simplify_redlines(str(tmp_path))
        assert count == 0
        assert "Error:" in msg

    def test_merges_adjacent_same_author_ins_and_del(self, tmp_path: Path) -> None:
        doc = _write_doc(
            tmp_path,
            "<w:p>"
            '<w:ins w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z"><w:r><w:t>A</w:t></w:r></w:ins>'
            '<w:ins w:id="2" w:author="Alice" w:date="2026-01-02T00:00:00Z"><w:r><w:t>B</w:t></w:r></w:ins>'
            '<w:ins w:id="3" w:author="Bob"><w:r><w:t>C</w:t></w:r></w:ins>'
            '<w:del w:id="4" w:author="Alice"><w:r><w:delText>X</w:delText></w:r></w:del>'
            '<w:del w:id="5" w:author="Alice"><w:r><w:delText>Y</w:delText></w:r></w:del>'
            "</w:p>",
        )

        count, msg = simplify_redlines(str(tmp_path))
        assert count == 2
        assert "Simplified 2 tracked changes" in msg

        result = doc.read_text(encoding="utf-8")
        assert result.count("<w:ins ") == 2  # Alice merged + Bob kept separate
        assert result.count("<w:del ") == 1  # Alice dels merged

    def test_does_not_merge_non_adjacent_changes(self, tmp_path: Path) -> None:
        _write_doc(
            tmp_path,
            "<w:p>"
            '<w:ins w:id="1" w:author="Alice"><w:r><w:t>A</w:t></w:r></w:ins>'
            "<w:r><w:t>separator</w:t></w:r>"
            '<w:ins w:id="2" w:author="Alice"><w:r><w:t>B</w:t></w:r></w:ins>'
            "</w:p>",
        )

        count, _ = simplify_redlines(str(tmp_path))
        assert count == 0

    def test_get_tracked_change_authors_and_infer_author(self, tmp_path: Path) -> None:
        orig_dir = build_minimal_docx_dir(
            tmp_path / "orig",
            '<w:p><w:ins w:id="1" w:author="Reviewer"><w:r><w:t>old</w:t></w:r></w:ins></w:p>',
        )
        orig_docx = zip_dir(orig_dir, tmp_path / "orig.docx")

        mod_dir = build_minimal_docx_dir(
            tmp_path / "mod",
            "<w:p>"
            '<w:ins w:id="1" w:author="Reviewer"><w:r><w:t>old</w:t></w:r></w:ins>'
            '<w:ins w:id="2" w:author="Editor"><w:r><w:t>new</w:t></w:r></w:ins>'
            '<w:del w:id="3" w:author="Editor"><w:r><w:delText>gone</w:delText></w:r></w:del>'
            "</w:p>",
        )

        counts = get_tracked_change_authors(mod_dir / "word" / "document.xml")
        assert counts == {"Reviewer": 1, "Editor": 2}
        assert infer_author(mod_dir, orig_docx) == "Editor"

        # No new changes -> default
        assert infer_author(orig_dir, orig_docx, default="Fallback") == "Fallback"

        # Multiple new authors -> ValueError
        multi_dir = build_minimal_docx_dir(
            tmp_path / "multi",
            "<w:p>"
            '<w:ins w:id="2" w:author="EditorA"><w:r><w:t>a</w:t></w:r></w:ins>'
            '<w:ins w:id="3" w:author="EditorB"><w:r><w:t>b</w:t></w:r></w:ins>'
            "</w:p>",
        )
        with pytest.raises(ValueError, match="Multiple authors"):
            infer_author(multi_dir, orig_docx)
