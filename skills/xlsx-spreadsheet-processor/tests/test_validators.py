"""Tests for office/validate.py and office/validators/{base,docx,pptx,redlining}.py."""

from __future__ import annotations

import sys
from pathlib import Path

import lxml.etree
import pytest

import validate as validate_cli
from validators.base import BaseSchemaValidator
from validators.docx import DOCXSchemaValidator
from validators.pptx import PPTXSchemaValidator
from validators.redlining import RedliningValidator
from conftest import (
    CT_NS,
    P_NS,
    REL_NS,
    R_NS,
    W_NS,
    build_minimal_docx_dir,
    build_minimal_pptx_dir,
    build_minimal_xlsx_dir,
    zip_dir,
)


class TestBaseSchemaValidator:
    def test_validate_is_abstract(self, minimal_xlsx_dir: Path) -> None:
        v = BaseSchemaValidator(minimal_xlsx_dir)
        with pytest.raises(NotImplementedError):
            v.validate()

    def test_validate_xml_and_namespaces(self, minimal_xlsx_dir: Path) -> None:
        v = BaseSchemaValidator(minimal_xlsx_dir, verbose=True)
        assert v.validate_xml() is True
        assert v.validate_namespaces() is True

        # Undeclared Ignorable namespace fails
        wb = minimal_xlsx_dir / "xl" / "workbook.xml"
        wb.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            'mc:Ignorable="x14ac"/>\n',
            encoding="utf-8",
        )
        assert BaseSchemaValidator(minimal_xlsx_dir).validate_namespaces() is False

        # Malformed XML fails
        wb.write_text("<workbook><unclosed>", encoding="utf-8")
        assert BaseSchemaValidator(minimal_xlsx_dir).validate_xml() is False

    def test_validate_unique_ids(self, tmp_path: Path) -> None:
        d = build_minimal_docx_dir(
            tmp_path / "dup_ids",
            "<w:p>"
            '<w:bookmarkStart w:id="1" w:name="a"/>'
            '<w:bookmarkStart w:id="1" w:name="b"/>'
            "</w:p>",
        )
        assert BaseSchemaValidator(d).validate_unique_ids() is False

        # Duplicates inside mc:AlternateContent are ignored
        d2 = build_minimal_docx_dir(
            tmp_path / "mc_ids",
            '<w:p xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
            '<w:bookmarkStart w:id="1" w:name="a"/>'
            '<mc:AlternateContent><mc:Choice Requires="w14">'
            '<w:bookmarkStart w:id="1" w:name="a"/>'
            "</mc:Choice></mc:AlternateContent>"
            "</w:p>",
        )
        assert BaseSchemaValidator(d2).validate_unique_ids() is True

    def test_validate_file_references_and_content_types(self, minimal_xlsx_dir: Path) -> None:
        # External https://example.com reference is allowed and ignored for local lookup
        rels = minimal_xlsx_dir / "_rels" / ".rels"
        rels.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<Relationships xmlns="{REL_NS}">\n'
            f'  <Relationship Id="rId1" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            f'Target="xl/workbook.xml"/>\n'
            f'  <Relationship Id="rId2" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
            f'Target="https://example.com/docs" TargetMode="External"/>\n'
            f"</Relationships>\n",
            encoding="utf-8",
        )
        v = BaseSchemaValidator(minimal_xlsx_dir, verbose=True)
        assert v.validate_file_references() is True
        assert v.validate_content_types() is True
        assert v.validate_all_relationship_ids() is True

        # Unreferenced file and undeclared media extension fail
        (minimal_xlsx_dir / "xl" / "orphan.png").write_bytes(b"\x89PNG")
        v2 = BaseSchemaValidator(minimal_xlsx_dir)
        assert v2.validate_file_references() is False
        assert v2.validate_content_types() is False

    def test_validate_against_xsd_and_template_tag_cleanup(self, minimal_xlsx_dir: Path, tmp_path: Path) -> None:
        orig_xlsx = zip_dir(minimal_xlsx_dir, tmp_path / "orig.xlsx")
        v = BaseSchemaValidator(minimal_xlsx_dir, original_file=orig_xlsx, verbose=True)
        assert v.validate_against_xsd() is True

        # Introduce an invalid element in xl/workbook.xml -> fails XSD
        wb = minimal_xlsx_dir / "xl" / "workbook.xml"
        wb.write_text(
            wb.read_text(encoding="utf-8").replace("</workbook>", "<bogusElement/></workbook>"),
            encoding="utf-8",
        )
        assert BaseSchemaValidator(minimal_xlsx_dir, original_file=orig_xlsx).validate_against_xsd() is False

        # Template tag removal strips {{tag}} outside :t elements and preserves :t
        doc = lxml.etree.ElementTree(
            lxml.etree.fromstring(
                f'<w:document xmlns:w="{W_NS}"><w:p>{{{{strip_me}}}}<w:t>{{{{keep_me}}}}</w:t></w:p></w:document>'
            )
        )
        cleaned, warnings = v._remove_template_tags_from_text_nodes(doc)
        assert len(warnings) == 1
        out_str = lxml.etree.tostring(cleaned, encoding="unicode")
        assert "strip_me" not in out_str
        assert "{{keep_me}}" in out_str

    def test_repair_whitespace_preservation(self, tmp_path: Path) -> None:
        d = build_minimal_docx_dir(
            tmp_path / "ws",
            "<w:p><w:r><w:t> leading space</w:t></w:r></w:p>",
        )
        v = BaseSchemaValidator(d)
        assert v.repair() == 1
        assert 'xml:space="preserve"' in (d / "word" / "document.xml").read_text(encoding="utf-8")


class TestDOCXSchemaValidator:
    def test_valid_minimal_docx_passes_all_checks(self, minimal_docx_dir: Path, tmp_path: Path) -> None:
        orig = zip_dir(minimal_docx_dir, tmp_path / "orig.docx")
        v = DOCXSchemaValidator(minimal_docx_dir, original_file=orig, verbose=True)
        assert v.validate() is True
        assert v.count_paragraphs_in_unpacked() == 1
        assert v.count_paragraphs_in_original() == 1

    def test_whitespace_deletions_insertions_checks(self, tmp_path: Path) -> None:
        d = build_minimal_docx_dir(
            tmp_path / "bad_docx",
            "<w:p>"
            "<w:r><w:t> trailing </w:t></w:r>"
            '<w:del w:id="1" w:author="A"><w:r><w:t>wrong</w:t></w:r></w:del>'
            '<w:ins w:id="2" w:author="A"><w:r><w:delText>also wrong</w:delText></w:r></w:ins>'
            "</w:p>",
        )
        v = DOCXSchemaValidator(d)
        assert v.validate_whitespace_preservation() is False
        assert v.validate_deletions() is False
        assert v.validate_insertions() is False

        assert v.repair() == 1
        assert DOCXSchemaValidator(d).validate_whitespace_preservation() is True

    def test_id_constraints_and_durable_id_repair(self, tmp_path: Path) -> None:
        d = build_minimal_docx_dir(tmp_path / "ids")
        doc = d / "word" / "document.xml"
        doc.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<w:document xmlns:w="{W_NS}" '
            f'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
            f'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid">\n'
            f'  <w:body><w:p w14:paraId="12345678" w16cid:durableId="FFFFFFFF">'
            f"<w:r><w:t>Hi</w:t></w:r></w:p></w:body>\n"
            f"</w:document>\n",
            encoding="utf-8",
        )
        numbering = d / "word" / "numbering.xml"
        numbering.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<w:numbering xmlns:w="{W_NS}" '
            f'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid">\n'
            f'  <w:num w:numId="1" w16cid:durableId="NOTADECIMAL"/>\n'
            f"</w:numbering>\n",
            encoding="utf-8",
        )

        v = DOCXSchemaValidator(d)
        assert v.validate_id_constraints() is False
        assert v.repair_durableId() == 2
        assert DOCXSchemaValidator(d).validate_id_constraints() is True

    def test_comment_markers_validation(self, tmp_path: Path) -> None:
        d = build_minimal_docx_dir(
            tmp_path / "comments",
            '<w:p><w:commentRangeStart w:id="1"/><w:r><w:t>Hi</w:t></w:r></w:p>',
        )
        (d / "word" / "comments.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<w:comments xmlns:w="{W_NS}"/>\n',
            encoding="utf-8",
        )
        assert DOCXSchemaValidator(d).validate_comment_markers() is False


class TestPPTXSchemaValidator:
    def test_valid_minimal_pptx_passes(self, minimal_pptx_dir: Path) -> None:
        v = PPTXSchemaValidator(minimal_pptx_dir, verbose=True)
        assert v.validate() is True

    def test_uuid_layout_duplicate_and_notes_checks(self, minimal_pptx_dir: Path) -> None:
        # Invalid UUID hex character ('G')
        slide1 = minimal_pptx_dir / "ppt" / "slides" / "slide1.xml"
        slide1.write_text(
            slide1.read_text(encoding="utf-8").replace(
                'id="1"', 'id="{GGGGGGGG-1111-2222-3333-444444444444}"'
            ),
            encoding="utf-8",
        )
        assert PPTXSchemaValidator(minimal_pptx_dir).validate_uuid_ids() is False

        # Duplicate slideLayout references & shared notesSlide references
        slide1_rels = minimal_pptx_dir / "ppt" / "slides" / "_rels" / "slide1.xml.rels"
        slide1_rels.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<Relationships xmlns="{REL_NS}">\n'
            f'  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>\n'
            f'  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>\n'
            f'  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>\n'
            f"</Relationships>\n",
            encoding="utf-8",
        )
        slide2_rels = minimal_pptx_dir / "ppt" / "slides" / "_rels" / "slide2.xml.rels"
        slide2_rels.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<Relationships xmlns="{REL_NS}">\n'
            f'  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>\n'
            f"</Relationships>\n",
            encoding="utf-8",
        )
        v = PPTXSchemaValidator(minimal_pptx_dir)
        assert v.validate_no_duplicate_slide_layouts() is False
        assert v.validate_notes_slide_references() is False

        # Invalid sldLayoutId r:id in slideMaster1.xml
        master = minimal_pptx_dir / "ppt" / "slideMasters" / "slideMaster1.xml"
        master.write_text(
            master.read_text(encoding="utf-8").replace('r:id="rId1"', 'r:id="rId999"'),
            encoding="utf-8",
        )
        assert PPTXSchemaValidator(minimal_pptx_dir).validate_slide_layout_ids() is False


class TestRedliningValidator:
    def test_missing_document_and_no_changes_pass(self, tmp_path: Path) -> None:
        orig_dir = build_minimal_docx_dir(tmp_path / "orig")
        orig_docx = zip_dir(orig_dir, tmp_path / "orig.docx")

        missing_v = RedliningValidator(tmp_path / "empty", orig_docx)
        assert missing_v.repair() == 0
        assert missing_v.validate() is False

        clean_v = RedliningValidator(orig_dir, orig_docx, verbose=True)
        assert clean_v.validate() is True

    def test_valid_tracked_changes_pass_and_untracked_edit_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        orig_dir = build_minimal_docx_dir(
            tmp_path / "orig", "<w:p><w:r><w:t>Hello world</w:t></w:r></w:p>"
        )
        orig_docx = zip_dir(orig_dir, tmp_path / "orig.docx")

        # Properly tracked deletion + insertion by Alice
        good_dir = build_minimal_docx_dir(
            tmp_path / "good",
            "<w:p>"
            "<w:r><w:t>Hello </w:t></w:r>"
            '<w:del w:id="1" w:author="Alice"><w:r><w:delText>world</w:delText></w:r></w:del>'
            '<w:ins w:id="2" w:author="Alice"><w:r><w:t>team</w:t></w:r></w:ins>'
            "</w:p>",
        )
        assert RedliningValidator(good_dir, orig_docx, author="Alice", verbose=True).validate() is True

        # Untracked edit alongside a tracked change -> fails
        bad_dir = build_minimal_docx_dir(
            tmp_path / "bad",
            "<w:p>"
            "<w:r><w:t>CHANGED </w:t></w:r>"
            '<w:ins w:id="2" w:author="Alice"><w:r><w:t>team</w:t></w:r></w:ins>'
            "</w:p>",
        )
        bad_v = RedliningValidator(bad_dir, orig_docx, author="Alice")
        # Avoid invoking git subprocess during tests; verify diff rendering directly
        monkeypatch.setattr(bad_v, "_get_git_word_diff", lambda _o, _m: "[-Hello world-]{+CHANGED +}")
        assert bad_v.validate() is False

        no_diff_msg = bad_v._generate_detailed_diff("a", "b")
        assert "Differences:" in no_diff_msg
        monkeypatch.setattr(bad_v, "_get_git_word_diff", lambda _o, _m: None)
        assert "git not available" in bad_v._generate_detailed_diff("a", "b")


class TestValidateCLI:
    def test_validate_cli_docx_pptx_autorepair_and_unsupported_xlsx(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        docx_dir = build_minimal_docx_dir(
            tmp_path / "cli_docx",
            "<w:p><w:r><w:t> needs space</w:t></w:r></w:p>",
        )
        docx_file = zip_dir(docx_dir, tmp_path / "cli.docx")

        # Auto-repair on unpacked directory with --original passes
        monkeypatch.setattr(
            sys,
            "argv",
            ["validate.py", str(docx_dir), "--original", str(docx_file), "--auto-repair"],
        )
        with pytest.raises(SystemExit) as exc:
            validate_cli.main()
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "Auto-repaired 1 issue(s)" in out
        assert "All validations PASSED!" in out

        # Packed valid PPTX passes
        pptx_dir = build_minimal_pptx_dir(tmp_path / "cli_pptx")
        pptx_file = zip_dir(pptx_dir, tmp_path / "cli.pptx")
        monkeypatch.setattr(sys, "argv", ["validate.py", str(pptx_file)])
        with pytest.raises(SystemExit) as exc:
            validate_cli.main()
        assert exc.value.code == 0

        # XLSX exits 1 as unsupported
        xlsx_dir = build_minimal_xlsx_dir(tmp_path / "cli_xlsx")
        xlsx_file = zip_dir(xlsx_dir, tmp_path / "cli.xlsx")
        monkeypatch.setattr(sys, "argv", ["validate.py", str(xlsx_file)])
        with pytest.raises(SystemExit) as exc:
            validate_cli.main()
        assert exc.value.code == 1
        assert "not supported for file type .xlsx" in capsys.readouterr().out
