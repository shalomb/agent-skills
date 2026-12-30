"""Tests for office/helpers/merge_runs.py and office/helpers/simplify_redlines.py."""

from __future__ import annotations

from pathlib import Path

import lxml.etree as ET
import pytest

from conftest import make_minimal_unpacked_docx, pack_dir_to_zip
from office.helpers.merge_runs import merge_runs
from office.helpers.simplify_redlines import (
    get_tracked_change_authors,
    infer_author,
    simplify_redlines,
)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"


def test_merge_runs_merges_matching_adjacent_runs_and_strips_noise(tmp_path: Path):
    body = """\
    <w:p>
      <w:r w:rsidR="00AA11BB">
        <w:rPr><w:b/></w:rPr>
        <w:t>Hello</w:t>
      </w:r>
      <w:proofErr w:type="spellStart"/>
      <w:r w:rsidR="00CC22DD">
        <w:rPr><w:b/></w:rPr>
        <w:t xml:space="preserve"> world </w:t>
      </w:r>
      <w:r>
        <w:rPr><w:i/></w:rPr>
        <w:t>italic</w:t>
      </w:r>
    </w:p>"""
    unpacked = make_minimal_unpacked_docx(tmp_path / "doc", body_xml=body)

    count, msg = merge_runs(str(unpacked))

    assert count == 1
    assert "Merged 1 runs" in msg

    root = ET.parse(str(unpacked / "word" / "document.xml")).getroot()
    assert root.findall(f".//{{{W_NS}}}proofErr") == []

    runs = root.findall(f".//{{{W_NS}}}r")
    assert len(runs) == 2
    for run in runs:
        assert all("rsid" not in k.lower() for k in run.attrib)

    first_t = runs[0].find(f"{{{W_NS}}}t")
    assert first_t is not None
    assert first_t.text == "Hello world "
    assert first_t.get(f"{{{XML_NS}}}space") == "preserve"

    second_t = runs[1].find(f"{{{W_NS}}}t")
    assert second_t is not None
    assert second_t.text == "italic"


def test_merge_runs_missing_document_returns_error(tmp_path: Path):
    count, msg = merge_runs(str(tmp_path / "missing"))
    assert count == 0
    assert msg.startswith("Error:")


def test_simplify_redlines_merges_same_author_only(tmp_path: Path):
    body = """\
    <w:p>
      <w:ins w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>first </w:t></w:r>
      </w:ins>
      <w:ins w:id="2" w:author="Alice" w:date="2026-01-02T00:00:00Z">
        <w:r><w:t>second</w:t></w:r>
      </w:ins>
      <w:ins w:id="3" w:author="Bob" w:date="2026-01-02T00:00:00Z">
        <w:r><w:t>other</w:t></w:r>
      </w:ins>
      <w:del w:id="4" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:delText>old1</w:delText></w:r>
      </w:del>
      <w:del w:id="5" w:author="Alice" w:date="2026-01-02T00:00:00Z">
        <w:r><w:delText>old2</w:delText></w:r>
      </w:del>
    </w:p>"""
    unpacked = make_minimal_unpacked_docx(tmp_path / "doc", body_xml=body)

    count, msg = simplify_redlines(str(unpacked))

    assert count == 2
    assert "Simplified 2 tracked changes" in msg

    root = ET.parse(str(unpacked / "word" / "document.xml")).getroot()
    ins_elems = root.findall(f".//{{{W_NS}}}ins")
    del_elems = root.findall(f".//{{{W_NS}}}del")
    assert len(ins_elems) == 2
    assert len(del_elems) == 1
    assert len(ins_elems[0].findall(f"{{{W_NS}}}r")) == 2
    assert len(del_elems[0].findall(f"{{{W_NS}}}r")) == 2


def test_simplify_redlines_missing_document_returns_error(tmp_path: Path):
    count, msg = simplify_redlines(str(tmp_path / "missing"))
    assert count == 0
    assert msg.startswith("Error:")


def test_get_tracked_change_authors_and_infer_author(tmp_path: Path):
    orig_body = """\
    <w:p>
      <w:ins w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>existing</w:t></w:r>
      </w:ins>
    </w:p>"""
    orig_dir = make_minimal_unpacked_docx(tmp_path / "orig", body_xml=orig_body)
    orig_docx = pack_dir_to_zip(orig_dir, tmp_path / "orig.docx")

    # Single new author (Bob)
    mod_body = """\
    <w:p>
      <w:ins w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>existing</w:t></w:r>
      </w:ins>
      <w:del w:id="2" w:author="Bob" w:date="2026-01-02T00:00:00Z">
        <w:r><w:delText>removed</w:delText></w:r>
      </w:del>
    </w:p>"""
    mod_dir = make_minimal_unpacked_docx(tmp_path / "mod_bob", body_xml=mod_body)

    authors = get_tracked_change_authors(mod_dir / "word" / "document.xml")
    assert authors == {"Alice": 1, "Bob": 1}
    assert infer_author(mod_dir, orig_docx) == "Bob"

    # No new changes -> default
    assert infer_author(orig_dir, orig_docx, default="Reviewer") == "Reviewer"

    # Multiple new authors -> raises ValueError
    multi_body = """\
    <w:p>
      <w:ins w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>existing</w:t></w:r>
      </w:ins>
      <w:ins w:id="2" w:author="Bob" w:date="2026-01-02T00:00:00Z">
        <w:r><w:t>from bob</w:t></w:r>
      </w:ins>
      <w:ins w:id="3" w:author="Carol" w:date="2026-01-03T00:00:00Z">
        <w:r><w:t>from carol</w:t></w:r>
      </w:ins>
    </w:p>"""
    multi_dir = make_minimal_unpacked_docx(tmp_path / "mod_multi", body_xml=multi_body)
    with pytest.raises(ValueError, match="Multiple authors"):
        infer_author(multi_dir, orig_docx)
