"""Offline tests for office/validators/{base,pptx,docx,redlining}.py."""

from __future__ import annotations

from pathlib import Path

import lxml.etree
import pytest

from conftest import build_unpacked_docx, zip_dir
from office.validators.base import BaseSchemaValidator
from office.validators.docx import DOCXSchemaValidator
from office.validators.pptx import PPTXSchemaValidator
from office.validators.redlining import RedliningValidator


# ---------------------------------------------------------------------------
# office/validators/base.py
# ---------------------------------------------------------------------------


def test_base_validator_not_implemented_and_xml_checks(unpacked_pptx: Path):
    base = BaseSchemaValidator(unpacked_pptx, verbose=True)
    with pytest.raises(NotImplementedError):
        base.validate()

    assert base.validate_xml() is True
    assert base.validate_namespaces() is True
    assert base.validate_unique_ids() is True
    assert base.validate_file_references() is True
    assert base.validate_content_types() is True

    # Malformed XML
    (unpacked_pptx / "ppt" / "slides" / "slide1.xml").write_text("<p:sld><unclosed>", encoding="utf-8")
    assert BaseSchemaValidator(unpacked_pptx).validate_xml() is False


def test_base_validator_namespaces_unique_ids_and_template_tags(unpacked_pptx: Path):
    slide1 = unpacked_pptx / "ppt" / "slides" / "slide1.xml"
    slide1.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<p:sld xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" mc:Ignorable="missingPrefix"/>',
        encoding="utf-8",
    )
    assert BaseSchemaValidator(unpacked_pptx).validate_namespaces() is False

    # Duplicate file-scoped sldId in presentation.xml
    pres = unpacked_pptx / "ppt" / "presentation.xml"
    pres.write_text(
        pres.read_text(encoding="utf-8").replace(
            '<p:sldId id="256" r:id="rId2"/>',
            '<p:sldId id="256" r:id="rId2"/><p:sldId id="256" r:id="rId2"/>',
        ),
        encoding="utf-8",
    )
    assert BaseSchemaValidator(unpacked_pptx).validate_unique_ids() is False

    # Template tag stripping skips :t elements and strips non-t elements
    doc = lxml.etree.ElementTree(
        lxml.etree.fromstring(
            '<root xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<other>keep {{strip}}</other><w:t>{{keep_me}}</w:t></root>"
        )
    )
    cleaned, warnings = BaseSchemaValidator(unpacked_pptx)._remove_template_tags_from_text_nodes(doc)
    assert len(warnings) == 1
    assert cleaned.getroot().find("other").text == "keep "
    assert cleaned.getroot().find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t").text == "{{keep_me}}"


def test_base_validator_file_refs_content_types_and_repair(unpacked_pptx: Path):
    # External URLs are ignored by validate_file_references
    slide1_rels = unpacked_pptx / "ppt" / "slides" / "_rels" / "slide1.xml.rels"
    slide1_rels.write_text(
        slide1_rels.read_text(encoding="utf-8").replace(
            "</Relationships>",
            '  <Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.com/docs" TargetMode="External"/>\n</Relationships>',
        ),
        encoding="utf-8",
    )
    assert BaseSchemaValidator(unpacked_pptx).validate_file_references() is True

    # Unreferenced PNG fails both file_references and content_types
    media = unpacked_pptx / "ppt" / "media"
    media.mkdir()
    (media / "orphan.png").write_bytes(b"png")
    v = BaseSchemaValidator(unpacked_pptx)
    assert v.validate_file_references() is False
    assert v.validate_content_types() is False


# ---------------------------------------------------------------------------
# office/validators/pptx.py
# ---------------------------------------------------------------------------


def test_pptx_validator_passes_valid_fixture(unpacked_pptx: Path, packed_pptx: Path):
    v = PPTXSchemaValidator(unpacked_pptx, packed_pptx, verbose=True)
    assert v.validate() is True


def test_pptx_validator_catches_uuid_layout_notes_and_rel_errors(unpacked_pptx: Path):
    # Invalid UUID hex character
    slide1 = unpacked_pptx / "ppt" / "slides" / "slide1.xml"
    slide1.write_text(
        slide1.read_text(encoding="utf-8").replace(
            'id="1"', 'id="{ZZZZZZZZ-1234-1234-1234-1234567890AB}"', 1
        ),
        encoding="utf-8",
    )
    assert PPTXSchemaValidator(unpacked_pptx).validate_uuid_ids() is False

    # Missing layout r:id in slideMaster1.xml
    master = unpacked_pptx / "ppt" / "slideMasters" / "slideMaster1.xml"
    master.write_text(
        master.read_text(encoding="utf-8").replace('r:id="rId1"', 'r:id="rId999"'),
        encoding="utf-8",
    )
    assert PPTXSchemaValidator(unpacked_pptx).validate_slide_layout_ids() is False

    # Duplicate slideLayout references in slide1.xml.rels
    slide1_rels = unpacked_pptx / "ppt" / "slides" / "_rels" / "slide1.xml.rels"
    slide1_rels.write_text(
        slide1_rels.read_text(encoding="utf-8").replace(
            "</Relationships>",
            '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>\n</Relationships>',
        ),
        encoding="utf-8",
    )
    assert PPTXSchemaValidator(unpacked_pptx).validate_no_duplicate_slide_layouts() is False

    # Two slides sharing the same notesSlide
    slide2_rels = unpacked_pptx / "ppt" / "slides" / "_rels" / "slide2.xml.rels"
    shared_notes_rel = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>\n'
        "</Relationships>\n"
    )
    slide1_rels.write_text(shared_notes_rel, encoding="utf-8")
    slide2_rels.write_text(shared_notes_rel, encoding="utf-8")
    assert PPTXSchemaValidator(unpacked_pptx).validate_notes_slide_references() is False

    # Broken r:id reference in presentation.xml
    pres = unpacked_pptx / "ppt" / "presentation.xml"
    pres.write_text(
        pres.read_text(encoding="utf-8").replace('r:id="rId2"', 'r:id="rId404"'),
        encoding="utf-8",
    )
    assert PPTXSchemaValidator(unpacked_pptx).validate_all_relationship_ids() is False


# ---------------------------------------------------------------------------
# office/validators/docx.py
# ---------------------------------------------------------------------------


def test_docx_validator_checks_and_repairs(tmp_path: Path):
    bad_doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid">'
        "  <w:body>"
        '    <w:p w14:paraId="80000001" w16cid:durableId="80000005">'
        '      <w:commentRangeStart w:id="10"/>'
        "      <w:r><w:t> leading space</w:t></w:r>"
        '      <w:del w:id="1" w:author="Alex"><w:r><w:t>bad del</w:t></w:r></w:del>'
        '      <w:ins w:id="2" w:author="Alex"><w:r><w:delText>bad ins</w:delText></w:r></w:ins>'
        "    </w:p>"
        "  </w:body>"
        "</w:document>"
    )
    unpacked = build_unpacked_docx(tmp_path / "bad_docx", bad_doc_xml)
    v = DOCXSchemaValidator(unpacked)

    assert v.validate_whitespace_preservation() is False
    assert v.validate_deletions() is False
    assert v.validate_insertions() is False
    assert v.validate_id_constraints() is False
    assert v.validate_comment_markers() is False
    assert v.count_paragraphs_in_unpacked() == 1

    # Repair fixes whitespace preservation and durableId
    repaired = v.repair()
    assert repaired == 2
    assert DOCXSchemaValidator(unpacked).validate_whitespace_preservation() is True


def test_docx_validator_valid_document_and_numbering_repair(unpacked_docx: Path, packed_docx: Path):
    numbering = unpacked_docx / "word" / "numbering.xml"
    numbering.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid">'
        '  <w:abstractNum w:abstractNumId="0" w16cid:durableId="3000000000"/>'
        "</w:numbering>",
        encoding="utf-8",
    )
    v = DOCXSchemaValidator(unpacked_docx, packed_docx, verbose=True)
    assert v.validate_id_constraints() is False
    assert v.repair_durableId() == 1
    assert DOCXSchemaValidator(unpacked_docx, packed_docx).validate_id_constraints() is True
    assert v.count_paragraphs_in_original() == 1


# ---------------------------------------------------------------------------
# office/validators/redlining.py
# ---------------------------------------------------------------------------


def test_redlining_validator_passes_and_detects_untracked_edits(
    unpacked_docx: Path, packed_docx: Path, monkeypatch: pytest.MonkeyPatch
):
    v_clean = RedliningValidator(unpacked_docx, packed_docx, verbose=True, author="Alex")
    assert v_clean.repair() == 0
    assert v_clean.validate() is True

    # Properly tracked insertion + deletion by Alex reverts to "Hello example.com"
    doc_xml = unpacked_docx / "word" / "document.xml"
    doc_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body>"
        "    <w:p>"
        '      <w:del w:id="1" w:author="Alex"><w:r><w:delText>Hello </w:delText></w:r></w:del>'
        '      <w:ins w:id="2" w:author="Alex"><w:r><w:t>Hi </w:t></w:r></w:ins>'
        "      <w:r><w:t>example.com</w:t></w:r>"
        "    </w:p>"
        "  </w:body>"
        "</w:document>",
        encoding="utf-8",
    )
    assert RedliningValidator(unpacked_docx, packed_docx, verbose=True, author="Alex").validate() is True

    # Untracked edit alongside Alex's tracked change must fail
    doc_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body>"
        "    <w:p>"
        '      <w:ins w:id="2" w:author="Alex"><w:r><w:t>Hi </w:t></w:r></w:ins>'
        "      <w:r><w:t>UNTRACKED example.com</w:t></w:r>"
        "    </w:p>"
        "  </w:body>"
        "</w:document>",
        encoding="utf-8",
    )
    v_fail = RedliningValidator(unpacked_docx, packed_docx, author="Alex")
    monkeypatch.setattr(v_fail, "_get_git_word_diff", lambda _a, _b: "[-Hello-] {+UNTRACKED+}")
    assert v_fail.validate() is False

    # Missing document.xml fails
    doc_xml.unlink()
    assert RedliningValidator(unpacked_docx, packed_docx, author="Alex").validate() is False
