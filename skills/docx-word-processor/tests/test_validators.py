"""Tests for office/validators/{base,docx,pptx,redlining}.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from conftest import make_minimal_unpacked_docx, pack_dir_to_zip
from office.validators.base import BaseSchemaValidator
from office.validators.docx import DOCXSchemaValidator
from office.validators.pptx import PPTXSchemaValidator
from office.validators.redlining import RedliningValidator


def test_base_validator_core_checks(tmp_path: Path):
    unpacked = make_minimal_unpacked_docx(tmp_path / "base_ok")
    v = BaseSchemaValidator(unpacked, verbose=True)

    with pytest.raises(NotImplementedError):
        v.validate()

    assert v.validate_xml() is True
    assert v.validate_namespaces() is True
    assert v.validate_unique_ids() is True
    assert v.validate_file_references() is True
    assert v.validate_all_relationship_ids() is True
    assert v.validate_content_types() is True

    # Malformed XML fails validate_xml
    bad_xml_dir = make_minimal_unpacked_docx(tmp_path / "bad_xml")
    (bad_xml_dir / "word" / "document.xml").write_text("<w:document><unclosed>", encoding="utf-8")
    assert BaseSchemaValidator(bad_xml_dir).validate_xml() is False

    # Undeclared mc:Ignorable prefix fails validate_namespaces
    bad_ns_dir = make_minimal_unpacked_docx(tmp_path / "bad_ns")
    (bad_ns_dir / "word" / "document.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'mc:Ignorable="w99"><w:body/></w:document>',
        encoding="utf-8",
    )
    assert BaseSchemaValidator(bad_ns_dir).validate_namespaces() is False

    # Broken .rels target & unreferenced file fail validate_file_references, external example.com allowed
    bad_refs_dir = make_minimal_unpacked_docx(
        tmp_path / "bad_refs",
        extra_files={"word/orphan.xml": "<root/>"},
    )
    (bad_refs_dir / "word" / "_rels" / "document.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
        'Target="https://example.com/docs" TargetMode="External"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="missing.xml"/>'
        "</Relationships>",
        encoding="utf-8",
    )
    assert BaseSchemaValidator(bad_refs_dir).validate_file_references() is False

    # Undeclared media extension fails validate_content_types
    media_dir = make_minimal_unpacked_docx(
        tmp_path / "media_ct",
        extra_files={"word/media/pic.png": b"\x89PNG\r\n\x1a\n"},
    )
    assert BaseSchemaValidator(media_dir).validate_content_types() is False


def test_docx_validator_checks_and_repair(tmp_path: Path):
    valid_dir = make_minimal_unpacked_docx(tmp_path / "docx_ok")
    assert DOCXSchemaValidator(valid_dir, verbose=True).validate() is True

    # Deletion with w:t fails
    del_body = """\
    <w:p>
      <w:del w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>wrong</w:t></w:r>
      </w:del>
    </w:p>"""
    del_dir = make_minimal_unpacked_docx(tmp_path / "docx_del", body_xml=del_body)
    assert DOCXSchemaValidator(del_dir).validate_deletions() is False

    # Insertion with w:delText fails
    ins_body = """\
    <w:p>
      <w:ins w:id="1" w:author="Alice" w:date="2026-01-01T00:00:00Z">
        <w:r><w:delText>wrong</w:delText></w:r>
      </w:ins>
    </w:p>"""
    ins_dir = make_minimal_unpacked_docx(tmp_path / "docx_ins", body_xml=ins_body)
    assert DOCXSchemaValidator(ins_dir).validate_insertions() is False

    # ID constraints: paraId >= 0x80000000 and durableId >= 0x7FFFFFFF (hex + decimal in numbering.xml)
    id_body = """\
    <w:p w14:paraId="80000000">
      <w:r><w:t>bad paraId</w:t></w:r>
    </w:p>"""
    id_dir = make_minimal_unpacked_docx(
        tmp_path / "docx_ids",
        body_xml=id_body,
        extra_files={
            "word/commentsIds.xml": (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<w16cid:commentsIds xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid">'
                '<w16cid:commentId w16cid:paraId="00000001" w16cid:durableId="FFFFFFFF"/>'
                "</w16cid:commentsIds>"
            ),
            "word/numbering.xml": (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid">'
                '<w:abstractNum w:abstractNumId="0" w16cid:durableId="2147483647"/>'
                "</w:numbering>"
            ),
        },
    )
    id_validator = DOCXSchemaValidator(id_dir)
    assert id_validator.validate_id_constraints() is False
    assert id_validator.repair_durableId() == 2

    # Comment marker validation: orphaned commentRangeStart fails
    orphan_body = """\
    <w:p>
      <w:commentRangeStart w:id="0"/>
      <w:r><w:t>unclosed comment</w:t></w:r>
    </w:p>"""
    orphan_dir = make_minimal_unpacked_docx(tmp_path / "docx_orphan_comment", body_xml=orphan_body)
    assert DOCXSchemaValidator(orphan_dir).validate_comment_markers() is False


def test_pptx_validator_uuid_layout_and_notes_checks(tmp_path: Path):
    ppt_dir = tmp_path / "ppt_case"
    (ppt_dir / "ppt" / "slideMasters" / "_rels").mkdir(parents=True)
    (ppt_dir / "ppt" / "slides" / "_rels").mkdir(parents=True)

    # Invalid UUID hex character ('G')
    (ppt_dir / "ppt" / "presentation.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<p:sldIdLst><p:sldId id="{GGGGGGGG-1111-2222-3333-444444444444}" r:id="rId1"/></p:sldIdLst>'
        "</p:presentation>",
        encoding="utf-8",
    )

    # slideMaster referencing missing slideLayout rId99
    (ppt_dir / "ppt" / "slideMasters" / "slideMaster1.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<p:sldMaster xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId99"/></p:sldLayoutIdLst>'
        "</p:sldMaster>",
        encoding="utf-8",
    )
    (ppt_dir / "ppt" / "slideMasters" / "_rels" / "slideMaster1.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" '
        'Target="../slideLayouts/slideLayout1.xml"/>'
        "</Relationships>",
        encoding="utf-8",
    )

    # Two slides sharing the same notesSlide and slide1 having duplicate slideLayout refs
    (ppt_dir / "ppt" / "slides" / "_rels" / "slide1.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout2.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>'
        "</Relationships>",
        encoding="utf-8",
    )
    (ppt_dir / "ppt" / "slides" / "_rels" / "slide2.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>'
        "</Relationships>",
        encoding="utf-8",
    )

    v = PPTXSchemaValidator(ppt_dir)
    assert v.validate_uuid_ids() is False
    assert v.validate_slide_layout_ids() is False
    assert v.validate_no_duplicate_slide_layouts() is False
    assert v.validate_notes_slide_references() is False


def test_redlining_validator_valid_and_untracked_edits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    orig_body = """\
    <w:p>
      <w:r><w:t>Original sentence.</w:t></w:r>
    </w:p>"""
    orig_dir = make_minimal_unpacked_docx(tmp_path / "orig", body_xml=orig_body)
    orig_docx = pack_dir_to_zip(orig_dir, tmp_path / "orig.docx")

    # Properly tracked replacement by Claude -> reverts to "Original sentence."
    tracked_body = """\
    <w:p>
      <w:del w:id="1" w:author="Claude" w:date="2026-01-01T00:00:00Z">
        <w:r><w:delText>Original</w:delText></w:r>
      </w:del>
      <w:ins w:id="2" w:author="Claude" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>Revised</w:t></w:r>
      </w:ins>
      <w:r><w:t xml:space="preserve"> sentence.</w:t></w:r>
    </w:p>"""
    tracked_dir = make_minimal_unpacked_docx(tmp_path / "tracked", body_xml=tracked_body)

    rv_ok = RedliningValidator(tracked_dir, orig_docx, verbose=True, author="Claude")
    assert rv_ok.repair() == 0
    assert rv_ok.validate() is True

    # Untracked edit mixed with a tracked insertion -> fails validation
    untracked_body = """\
    <w:p>
      <w:ins w:id="2" w:author="Claude" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>Added </w:t></w:r>
      </w:ins>
      <w:r><w:t>Silently modified sentence.</w:t></w:r>
    </w:p>"""
    untracked_dir = make_minimal_unpacked_docx(tmp_path / "untracked", body_xml=untracked_body)

    monkeypatch.setattr(RedliningValidator, "_get_git_word_diff", lambda self, a, b: None)
    rv_fail = RedliningValidator(untracked_dir, orig_docx, author="Claude")
    assert rv_fail.validate() is False
