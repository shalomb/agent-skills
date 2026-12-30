"""Tests for office/pack.py, office/unpack.py, and office/validate.py."""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

from conftest import OFFICE_DIR, make_minimal_unpacked_docx, pack_dir_to_zip, subprocess_env
from office import pack as pack_mod
from office import unpack as unpack_mod


def _run_office_script(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(OFFICE_DIR / script_name), *args],
        capture_output=True,
        text=True,
        env=subprocess_env(),
    )


def test_pack_and_unpack_roundtrip_and_condense_xml(tmp_path: Path):
    body = """\
    <!-- comment that pack.py should strip -->
    <w:p>
      <w:r><w:t>Hello </w:t></w:r>
      <w:r><w:t>\u201cworld\u201d</w:t></w:r>
    </w:p>"""
    src_dir = make_minimal_unpacked_docx(tmp_path / "src", body_xml=body)
    packed_docx = tmp_path / "packed.docx"

    _, msg = pack_mod.pack(str(src_dir), str(packed_docx), validate=False)
    assert "Successfully packed" in msg
    assert packed_docx.is_file()

    # Verify XML comment was removed during condensation
    with zipfile.ZipFile(packed_docx, "r") as zf:
        raw_doc = zf.read("word/document.xml").decode("utf-8")
        assert "comment that pack.py should strip" not in raw_doc

    # Unpack with default merge_runs + smart quote escaping
    unpacked_dir = tmp_path / "unpacked"
    _, unpack_msg = unpack_mod.unpack(str(packed_docx), str(unpacked_dir))
    assert "Unpacked" in unpack_msg
    assert "merged 1 runs" in unpack_msg

    doc_text = (unpacked_dir / "word" / "document.xml").read_text(encoding="utf-8")
    assert "&#x201C;" in doc_text
    assert "&#x201D;" in doc_text

    # Re-pack with validation enabled against original
    repacked_docx = tmp_path / "repacked.docx"
    _, repack_msg = pack_mod.pack(
        str(unpacked_dir),
        str(repacked_docx),
        original_file=str(packed_docx),
        validate=True,
    )
    assert "Successfully packed" in repack_msg
    assert repacked_docx.is_file()


def test_pack_cli_validation_failure_and_error_cases(tmp_path: Path):
    orig_dir = make_minimal_unpacked_docx(tmp_path / "orig")
    orig_docx = pack_dir_to_zip(orig_dir, tmp_path / "orig.docx")

    bad_body = """\
    <w:p>
      <w:del w:id="1" w:author="Claude" w:date="2026-01-01T00:00:00Z">
        <w:r><w:t>must use delText</w:t></w:r>
      </w:del>
    </w:p>"""
    bad_dir = make_minimal_unpacked_docx(tmp_path / "bad", body_xml=bad_body)

    proc = _run_office_script(
        "pack.py",
        str(bad_dir),
        str(tmp_path / "bad.docx"),
        "--original",
        str(orig_docx),
        "--validate",
        "true",
    )
    assert proc.returncode == 1
    assert "Validation failed" in proc.stdout

    # Unsupported extension
    _, err_msg = pack_mod.pack(str(orig_dir), str(tmp_path / "out.txt"), validate=False)
    assert "Error:" in err_msg

    # Non-directory input
    _, dir_err = pack_mod.pack(str(orig_docx), str(tmp_path / "out.docx"), validate=False)
    assert "not a directory" in dir_err


def test_unpack_cli_error_cases_and_flags(tmp_path: Path):
    # Missing file
    proc_missing = _run_office_script("unpack.py", str(tmp_path / "nope.docx"), str(tmp_path / "out"))
    assert proc_missing.returncode == 1
    assert "does not exist" in proc_missing.stdout

    # Invalid extension
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("hello", encoding="utf-8")
    _, ext_msg = unpack_mod.unpack(str(txt_file), str(tmp_path / "out_txt"))
    assert "must be a .docx, .pptx, or .xlsx" in ext_msg

    # Corrupted zip
    bad_zip = tmp_path / "corrupt.docx"
    bad_zip.write_text("not a zip", encoding="utf-8")
    _, zip_msg = unpack_mod.unpack(str(bad_zip), str(tmp_path / "out_bad"))
    assert "not a valid Office file" in zip_msg

    # CLI with --merge-runs false --simplify-redlines false
    body = """\
    <w:p>
      <w:r><w:t>Part1</w:t></w:r>
      <w:r><w:t>Part2</w:t></w:r>
    </w:p>"""
    src_dir = make_minimal_unpacked_docx(tmp_path / "src_nomerge", body_xml=body)
    src_docx = pack_dir_to_zip(src_dir, tmp_path / "src_nomerge.docx")
    out_dir = tmp_path / "unpacked_nomerge"
    proc_ok = _run_office_script(
        "unpack.py",
        str(src_docx),
        str(out_dir),
        "--merge-runs",
        "false",
        "--simplify-redlines",
        "false",
    )
    assert proc_ok.returncode == 0
    assert "merged" not in proc_ok.stdout
    assert "simplified" not in proc_ok.stdout


def test_validate_cli_passes_and_auto_repairs(tmp_path: Path):
    # Valid packed docx
    valid_dir = make_minimal_unpacked_docx(tmp_path / "valid")
    valid_docx = pack_dir_to_zip(valid_dir, tmp_path / "valid.docx")

    proc_ok = _run_office_script("validate.py", str(valid_docx), "-v")
    assert proc_ok.returncode == 0
    assert "All validations PASSED!" in proc_ok.stdout

    # Unpacked directory with missing xml:space="preserve" -> fails without --auto-repair, passes with it
    ws_body = """\
    <w:p>
      <w:r><w:t> leading space</w:t></w:r>
    </w:p>"""
    ws_dir = make_minimal_unpacked_docx(tmp_path / "ws", body_xml=ws_body)

    proc_fail = _run_office_script("validate.py", str(ws_dir), "--original", str(valid_docx))
    assert proc_fail.returncode == 1
    assert "whitespace preservation" in proc_fail.stdout

    proc_repaired = _run_office_script(
        "validate.py", str(ws_dir), "--original", str(valid_docx), "--auto-repair"
    )
    assert proc_repaired.returncode == 0
    assert "Auto-repaired" in proc_repaired.stdout
    assert "All validations PASSED!" in proc_repaired.stdout

    # Unsupported extension (.xlsx) exits 1
    xlsx_file = tmp_path / "sheet.xlsx"
    pack_dir_to_zip(valid_dir, xlsx_file)
    proc_xlsx = _run_office_script("validate.py", str(xlsx_file))
    assert proc_xlsx.returncode == 1
    assert "not supported" in proc_xlsx.stdout
