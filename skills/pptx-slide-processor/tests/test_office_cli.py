"""Offline tests for office/pack.py, office/unpack.py, office/validate.py, and office/soffice.py."""

from __future__ import annotations

import socket
import subprocess
from pathlib import Path

import pytest

from conftest import build_unpacked_docx, run_script, zip_dir
from office import pack as pack_mod
from office import soffice as soffice_mod
from office import unpack as unpack_mod


# ---------------------------------------------------------------------------
# office/pack.py & office/unpack.py
# ---------------------------------------------------------------------------


def test_pack_and_unpack_pptx_roundtrip(unpacked_pptx: Path, tmp_path: Path):
    # Add an XML comment and smart quotes to verify pack strips comments and unpack escapes quotes
    slide1 = unpacked_pptx / "ppt" / "slides" / "slide1.xml"
    slide1.write_text(
        slide1.read_text(encoding="utf-8").replace(
            "<p:clrMapOvr>",
            "<!-- temporary comment -->\n  <p:clrMapOvr>",
        ),
        encoding="utf-8",
    )

    out_pptx = tmp_path / "out.pptx"
    _, msg = pack_mod.pack(str(unpacked_pptx), str(out_pptx), validate=False)
    assert "Successfully packed" in msg
    assert out_pptx.exists()

    re_unpacked = tmp_path / "re_unpacked"
    _, umsg = unpack_mod.unpack(str(out_pptx), str(re_unpacked))
    assert "Unpacked" in umsg
    re_slide1 = (re_unpacked / "ppt" / "slides" / "slide1.xml").read_text(encoding="utf-8")
    assert "temporary comment" not in re_slide1
    assert "<p:sld" in re_slide1


def test_pack_with_validation_passes_and_fails(unpacked_pptx: Path, packed_pptx: Path, tmp_path: Path):
    out_ok = tmp_path / "validated.pptx"
    _, msg = pack_mod.pack(str(unpacked_pptx), str(out_ok), original_file=str(packed_pptx), validate=True)
    assert "Successfully packed" in msg
    assert out_ok.exists()

    # Corrupt slide1.xml so validation fails
    (unpacked_pptx / "ppt" / "slides" / "slide1.xml").write_text("<p:sld><broken", encoding="utf-8")
    out_bad = tmp_path / "bad.pptx"
    _, bad_msg = pack_mod.pack(str(unpacked_pptx), str(out_bad), original_file=str(packed_pptx), validate=True)
    assert "Error: Validation failed" in bad_msg
    assert not out_bad.exists()


def test_pack_error_paths(unpacked_pptx: Path, tmp_path: Path):
    _, msg1 = pack_mod.pack(str(tmp_path / "missing_dir"), str(tmp_path / "a.pptx"))
    assert "Error:" in msg1

    _, msg2 = pack_mod.pack(str(unpacked_pptx), str(tmp_path / "a.txt"))
    assert "Error:" in msg2


def test_unpack_docx_merges_runs_simplifies_redlines_and_escapes_quotes(tmp_path: Path):
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "  <w:body>"
        "    <w:p>"
        '      <w:r w:rsidR="00123456"><w:t>Hello </w:t></w:r>'
        '      <w:r><w:t>\u201cexample.com\u201d</w:t></w:r>'
        '      <w:ins w:id="1" w:author="Alex"><w:r><w:t>a</w:t></w:r></w:ins>'
        '      <w:ins w:id="2" w:author="Alex"><w:r><w:t>b</w:t></w:r></w:ins>'
        "    </w:p>"
        "  </w:body>"
        "</w:document>"
    )
    src = build_unpacked_docx(tmp_path / "src_docx", doc_xml)
    docx_file = zip_dir(src, tmp_path / "in.docx")

    out_dir = tmp_path / "out_docx"
    _, msg = unpack_mod.unpack(str(docx_file), str(out_dir), merge_runs=True, simplify_redlines=True)
    assert "simplified 1 tracked changes" in msg
    assert "merged" in msg
    unpacked_xml = (out_dir / "word" / "document.xml").read_text(encoding="utf-8")
    assert "&#x201C;" in unpacked_xml
    assert "&#x201D;" in unpacked_xml


def test_unpack_error_paths(tmp_path: Path):
    _, msg1 = unpack_mod.unpack(str(tmp_path / "missing.pptx"), str(tmp_path / "o1"))
    assert "Error:" in msg1

    txt = tmp_path / "plain.txt"
    txt.write_text("x", encoding="utf-8")
    _, msg2 = unpack_mod.unpack(str(txt), str(tmp_path / "o2"))
    assert "Error:" in msg2

    bad_zip = tmp_path / "corrupt.pptx"
    bad_zip.write_bytes(b"not a zip")
    _, msg3 = unpack_mod.unpack(str(bad_zip), str(tmp_path / "o3"))
    assert "not a valid Office file" in msg3


def test_pack_and_unpack_cli(unpacked_pptx: Path, tmp_path: Path):
    packed = tmp_path / "cli.pptx"
    res_pack = run_script("office/pack.py", [str(unpacked_pptx), str(packed), "--validate", "false"])
    assert res_pack.returncode == 0
    assert "Successfully packed" in res_pack.stdout

    unpacked_out = tmp_path / "cli_unpacked"
    res_unpack = run_script("office/unpack.py", [str(packed), str(unpacked_out)])
    assert res_unpack.returncode == 0
    assert "Unpacked" in res_unpack.stdout


# ---------------------------------------------------------------------------
# office/validate.py
# ---------------------------------------------------------------------------


def test_validate_cli_pptx_and_docx(
    unpacked_pptx: Path, packed_pptx: Path, unpacked_docx: Path, packed_docx: Path, tmp_path: Path
):
    # Packed PPTX
    res_packed = run_script("office/validate.py", [str(packed_pptx), "-v"])
    assert res_packed.returncode == 0, res_packed.stdout + res_packed.stderr
    assert "All validations PASSED!" in res_packed.stdout

    # Unpacked PPTX with --original
    res_unpacked = run_script(
        "office/validate.py", [str(unpacked_pptx), "--original", str(packed_pptx)]
    )
    assert res_unpacked.returncode == 0, res_unpacked.stdout + res_unpacked.stderr
    assert "All validations PASSED!" in res_unpacked.stdout

    # DOCX with --original and --auto-repair
    doc_xml = unpacked_docx / "word" / "document.xml"
    doc_xml.write_text(
        doc_xml.read_text(encoding="utf-8").replace(
            "<w:t>Hello example.com</w:t>",
            "<w:t> Hello example.com </w:t>",
        ),
        encoding="utf-8",
    )
    res_docx = run_script(
        "office/validate.py",
        [str(unpacked_docx), "--original", str(packed_docx), "--auto-repair"],
    )
    assert res_docx.returncode == 0, res_docx.stdout + res_docx.stderr
    assert "Auto-repaired" in res_docx.stdout
    assert "All validations PASSED!" in res_docx.stdout

    # Unsupported extension (.xlsx) exits 1
    fake_xlsx = tmp_path / "sheet.xlsx"
    zip_dir(unpacked_pptx, fake_xlsx)
    res_xlsx = run_script("office/validate.py", [str(fake_xlsx)])
    assert res_xlsx.returncode == 1
    assert "Validation not supported" in res_xlsx.stdout


# ---------------------------------------------------------------------------
# office/soffice.py
# ---------------------------------------------------------------------------


def test_soffice_env_and_shim_detection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)
    env = soffice_mod.get_soffice_env()
    assert env["SAL_USE_VCLPLUGIN"] == "svp"

    fake_shim = tmp_path / "fake_shim.so"
    fake_shim.write_bytes(b"")
    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: True)
    monkeypatch.setattr(soffice_mod, "_ensure_shim", lambda: fake_shim)
    env_shimmed = soffice_mod.get_soffice_env()
    assert env_shimmed["SAL_USE_VCLPLUGIN"] == "svp"
    assert env_shimmed["LD_PRELOAD"] == str(fake_shim)


def test_soffice_needs_shim_handles_oserror(monkeypatch: pytest.MonkeyPatch):
    def _blocked(*_args, **_kwargs):
        raise OSError("AF_UNIX blocked")

    monkeypatch.setattr(socket, "socket", _blocked)
    assert soffice_mod._needs_shim() is True


def test_run_soffice_delegates_to_subprocess(monkeypatch: pytest.MonkeyPatch):
    captured: dict = {}

    def _fake_run(cmd, env=None, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = env
        return subprocess.CompletedProcess(cmd, 0, "ok", "")

    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)
    monkeypatch.setattr(soffice_mod.subprocess, "run", _fake_run)

    res = soffice_mod.run_soffice(["--version"], capture_output=True)
    assert res.returncode == 0
    assert captured["cmd"] == ["soffice", "--version"]
    assert captured["env"]["SAL_USE_VCLPLUGIN"] == "svp"
