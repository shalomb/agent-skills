"""Offline tests for office/helpers/merge_runs.py and office/helpers/simplify_redlines.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from conftest import build_unpacked_docx, zip_dir
from office.helpers.merge_runs import merge_runs
from office.helpers.simplify_redlines import (
    get_tracked_change_authors,
    infer_author,
    simplify_redlines,
)


# ---------------------------------------------------------------------------
# office/helpers/merge_runs.py
# ---------------------------------------------------------------------------


def test_merge_runs_merges_matching_and_preserves_distinct_formatting(tmp_path: Path):
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body>"
        "    <w:p>"
        '      <w:r w:rsidR="00AA11BB"><w:rPr><w:b/></w:rPr><w:t>Hel</w:t></w:r>'
        '      <w:proofErr w:type="spellStart"/>'
        '      <w:r w:rsidR="00CC22DD"><w:rPr><w:b/></w:rPr><w:t>lo </w:t></w:r>'
        '      <w:r><w:rPr><w:i/></w:rPr><w:t>example.com</w:t></w:r>'
        "    </w:p>"
        "  </w:body>"
        "</w:document>"
    )
    unpacked = build_unpacked_docx(tmp_path / "docx_merge", doc_xml)

    count, msg = merge_runs(str(unpacked))
    assert count == 1
    assert "Merged 1 runs" in msg

    result = (unpacked / "word" / "document.xml").read_text(encoding="utf-8")
    assert "proofErr" not in result
    assert "rsidR" not in result
    assert 'xml:space="preserve">Hello </w:t>' in result
    assert "<w:t>example.com</w:t>" in result


def test_merge_runs_missing_document_returns_error(tmp_path: Path):
    count, msg = merge_runs(str(tmp_path / "empty"))
    assert count == 0
    assert "Error:" in msg


# ---------------------------------------------------------------------------
# office/helpers/simplify_redlines.py
# ---------------------------------------------------------------------------


def test_simplify_redlines_merges_same_author_adjacent_only(tmp_path: Path):
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body>"
        "    <w:p>"
        '      <w:ins w:id="1" w:author="Alex" w:date="2025-01-01T00:00:00Z"><w:r><w:t>A</w:t></w:r></w:ins>'
        '      <w:ins w:id="2" w:author="Alex" w:date="2025-01-02T00:00:00Z"><w:r><w:t>B</w:t></w:r></w:ins>'
        '      <w:ins w:id="3" w:author="Jordan"><w:r><w:t>C</w:t></w:r></w:ins>'
        '      <w:del w:id="4" w:author="Alex"><w:r><w:delText>X</w:delText></w:r></w:del>'
        '      <w:del w:id="5" w:author="Alex"><w:r><w:delText>Y</w:delText></w:r></w:del>'
        "    </w:p>"
        "  </w:body>"
        "</w:document>"
    )
    unpacked = build_unpacked_docx(tmp_path / "docx_redlines", doc_xml)

    count, msg = simplify_redlines(str(unpacked))
    assert count == 2
    assert "Simplified 2 tracked changes" in msg

    authors = get_tracked_change_authors(unpacked / "word" / "document.xml")
    assert authors == {"Alex": 2, "Jordan": 1}


def test_infer_author_single_default_and_conflict(unpacked_docx: Path, packed_docx: Path, tmp_path: Path):
    # No tracked changes -> default
    assert infer_author(unpacked_docx, packed_docx, default="Fallback") == "Fallback"

    # Single new author
    doc_xml = unpacked_docx / "word" / "document.xml"
    doc_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body><w:p>"
        '    <w:ins w:id="1" w:author="Alex"><w:r><w:t>added</w:t></w:r></w:ins>'
        "  </w:p></w:body>"
        "</w:document>",
        encoding="utf-8",
    )
    assert infer_author(unpacked_docx, packed_docx) == "Alex"

    # Multiple new authors -> ValueError
    doc_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body><w:p>"
        '    <w:ins w:id="1" w:author="Alex"><w:r><w:t>a</w:t></w:r></w:ins>'
        '    <w:del w:id="2" w:author="Jordan"><w:r><w:delText>b</w:delText></w:r></w:del>'
        "  </w:p></w:body>"
        "</w:document>",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Multiple authors"):
        infer_author(unpacked_docx, packed_docx)

    # Missing document.xml
    count, msg = simplify_redlines(str(tmp_path / "missing"))
    assert count == 0
    assert "Error:" in msg
