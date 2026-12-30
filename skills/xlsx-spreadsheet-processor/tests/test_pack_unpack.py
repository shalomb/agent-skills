"""Tests for office/pack.py and office/unpack.py."""

from __future__ import annotations

import zipfile
from pathlib import Path

from office.pack import _condense_xml, pack
from office.unpack import unpack
from conftest import W_NS, build_minimal_docx_dir, build_minimal_xlsx_dir, zip_dir


class TestUnpack:
    def test_error_on_missing_file(self, tmp_path: Path) -> None:
        _, msg = unpack(str(tmp_path / "missing.xlsx"), str(tmp_path / "out"))
        assert "Error:" in msg
        assert "does not exist" in msg

    def test_error_on_unsupported_extension(self, tmp_path: Path) -> None:
        bad = tmp_path / "notes.txt"
        bad.write_text("hello", encoding="utf-8")
        _, msg = unpack(str(bad), str(tmp_path / "out"))
        assert "Error:" in msg
        assert ".docx, .pptx, or .xlsx" in msg

    def test_error_on_bad_zip(self, tmp_path: Path) -> None:
        bad = tmp_path / "corrupt.xlsx"
        bad.write_bytes(b"not a zip archive")
        _, msg = unpack(str(bad), str(tmp_path / "out"))
        assert "Error:" in msg
        assert "not a valid Office file" in msg

    def test_unpack_xlsx_pretty_prints_and_escapes_smart_quotes(self, tmp_path: Path) -> None:
        src = build_minimal_xlsx_dir(tmp_path / "src_xlsx")
        sheet = src / "xl" / "worksheets" / "sheet1.xml"
        sheet.write_text(
            sheet.read_text(encoding="utf-8").replace(
                "<v>42</v>", '<t>\u201cHello\u201d \u2018world\u2019</t>'
            ),
            encoding="utf-8",
        )
        xlsx_path = zip_dir(src, tmp_path / "sample.xlsx")

        out_dir = tmp_path / "unpacked_xlsx"
        _, msg = unpack(str(xlsx_path), str(out_dir))
        assert "Unpacked" in msg
        assert "XML files" in msg

        unpacked_sheet = (out_dir / "xl" / "worksheets" / "sheet1.xml").read_text(encoding="utf-8")
        assert "&#x201C;Hello&#x201D;" in unpacked_sheet
        assert "&#x2018;world&#x2019;" in unpacked_sheet
        assert "\n  " in unpacked_sheet

    def test_unpack_docx_runs_merge_and_simplify_helpers(self, tmp_path: Path) -> None:
        src = build_minimal_docx_dir(
            tmp_path / "src_docx",
            "<w:p>"
            '<w:ins w:id="1" w:author="Alice"><w:r><w:t>Hi </w:t></w:r></w:ins>'
            '<w:ins w:id="2" w:author="Alice"><w:r><w:t>there</w:t></w:r></w:ins>'
            "</w:p>",
        )
        docx_path = zip_dir(src, tmp_path / "sample.docx")

        out_dir = tmp_path / "unpacked_docx"
        _, msg = unpack(str(docx_path), str(out_dir), merge_runs=True, simplify_redlines=True)
        assert "simplified 1 tracked changes" in msg
        assert "merged 1 runs" in msg

        # Disabling both helpers skips them
        out_dir_raw = tmp_path / "unpacked_docx_raw"
        _, msg_raw = unpack(
            str(docx_path), str(out_dir_raw), merge_runs=False, simplify_redlines=False
        )
        assert "simplified" not in msg_raw
        assert "merged" not in msg_raw


class TestPack:
    def test_error_on_non_directory_or_bad_extension(self, tmp_path: Path) -> None:
        _, msg = pack(str(tmp_path / "nope"), str(tmp_path / "out.xlsx"))
        assert "Error:" in msg
        assert "not a directory" in msg

        d = tmp_path / "dir"
        d.mkdir()
        _, msg2 = pack(str(d), str(tmp_path / "out.zip"))
        assert "Error:" in msg2
        assert ".docx, .pptx, or .xlsx" in msg2

    def test_pack_unpack_roundtrip_xlsx_and_condense_xml(self, tmp_path: Path) -> None:
        src = build_minimal_xlsx_dir(tmp_path / "src_xlsx")
        # Add an XML comment and pretty-print whitespace plus a :t element with spaces
        wb = src / "xl" / "workbook.xml"
        wb.write_text(
            wb.read_text(encoding="utf-8").replace(
                "<sheets>", "<!-- remove me -->\n  <sheets>"
            ),
            encoding="utf-8",
        )
        out_xlsx = tmp_path / "packed.xlsx"
        _, msg = pack(str(src), str(out_xlsx), validate=False)
        assert "Successfully packed" in msg
        assert out_xlsx.exists()

        with zipfile.ZipFile(out_xlsx, "r") as zf:
            names = set(zf.namelist())
            assert "[Content_Types].xml" in names
            assert "xl/workbook.xml" in names
            assert "xl/worksheets/sheet1.xml" in names
            packed_wb = zf.read("xl/workbook.xml").decode("utf-8")
            assert "remove me" not in packed_wb

    def test_condense_xml_preserves_text_inside_t_elements(self, tmp_path: Path) -> None:
        xml_file = tmp_path / "doc.xml"
        xml_file.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<w:document xmlns:w="{W_NS}">\n'
            f"  <!-- comment -->\n"
            f'  <w:t xml:space="preserve">   </w:t>\n'
            f"</w:document>\n",
            encoding="utf-8",
        )
        _condense_xml(xml_file)
        condensed = xml_file.read_text(encoding="utf-8")
        assert "comment" not in condensed
        assert '<w:t xml:space="preserve">   </w:t>' in condensed

    def test_pack_docx_with_validation_pass_and_fail(self, tmp_path: Path) -> None:
        orig_dir = build_minimal_docx_dir(tmp_path / "orig_docx")
        orig_docx = zip_dir(orig_dir, tmp_path / "orig.docx")

        # Valid modified docx with fallback infer_author_func raising ValueError
        def _bad_infer(_u, _o):
            raise ValueError("ambiguous authors")

        out_ok = tmp_path / "ok.docx"
        _, msg_ok = pack(
            str(orig_dir),
            str(out_ok),
            original_file=str(orig_docx),
            validate=True,
            infer_author_func=_bad_infer,
        )
        assert "Successfully packed" in msg_ok
        assert out_ok.exists()

        # Invalid XML fails validation and refuses to pack
        bad_dir = build_minimal_docx_dir(tmp_path / "bad_docx")
        (bad_dir / "word" / "document.xml").write_text("<w:document><broken>", encoding="utf-8")
        out_bad = tmp_path / "bad.docx"
        _, msg_bad = pack(
            str(bad_dir), str(out_bad), original_file=str(orig_docx), validate=True
        )
        assert "Error: Validation failed" in msg_bad
        assert not out_bad.exists()
