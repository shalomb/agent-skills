"""Tests for comment.py, accept_changes.py, and office/soffice.py."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import lxml.etree as ET
import pytest

import accept_changes as accept_changes_mod
import comment as comment_mod
from conftest import OFFICE_DIR, SCRIPTS_DIR, make_minimal_unpacked_docx, pack_dir_to_zip, subprocess_env
from office import soffice as soffice_mod
from office.validators.docx import DOCXSchemaValidator


def _make_fake_soffice(bin_dir: Path, exit_code: int = 0, stderr: str = "") -> Path:
    """Create an executable fake `soffice` script that logs its invocations."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    log_file = bin_dir / "soffice_calls.log"
    script = bin_dir / "soffice"
    script.write_text(
        "#!/bin/sh\n"
        f'echo "$*" >> "{log_file}"\n'
        f'if [ -n "{stderr}" ]; then echo "{stderr}" >&2; fi\n'
        f"exit {exit_code}\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return log_file


def test_comment_add_reply_and_docx_validation(tmp_path: Path):
    unpacked = make_minimal_unpacked_docx(tmp_path / "doc")

    # Add root comment with smart quote
    para0, msg0 = comment_mod.add_comment(
        str(unpacked), 0, "Check \u2019example.com\u2019 reference", author="Reviewer", initials="R"
    )
    assert len(para0) == 8
    assert "Added comment 0" in msg0

    # All 4 comment parts created and wired into rels and [Content_Types].xml
    word = unpacked / "word"
    for fname in ("comments.xml", "commentsExtended.xml", "commentsIds.xml", "commentsExtensible.xml"):
        assert (word / fname).is_file()

    comments_text = (word / "comments.xml").read_text(encoding="utf-8")
    assert "&#x2019;" in comments_text
    assert 'w:author="Reviewer"' in comments_text

    rels_text = (word / "_rels" / "document.xml.rels").read_text(encoding="utf-8")
    assert "comments.xml" in rels_text
    assert "commentsExtended.xml" in rels_text
    assert "commentsIds.xml" in rels_text
    assert "commentsExtensible.xml" in rels_text

    ct_text = (unpacked / "[Content_Types].xml").read_text(encoding="utf-8")
    assert "/word/comments.xml" in ct_text
    assert "/word/commentsExtensible.xml" in ct_text

    # Add reply to comment 0
    para1, msg1 = comment_mod.add_comment(
        str(unpacked), 1, "Fixed!", author="Author", initials="A", parent_id=0
    )
    assert len(para1) == 8
    assert "Added reply 1" in msg1

    ext_root = ET.parse(str(word / "commentsExtended.xml")).getroot()
    w15 = "http://schemas.microsoft.com/office/word/2012/wordml"
    parents = [
        elem.get(f"{{{w15}}}paraIdParent")
        for elem in ext_root.findall(f".//{{{w15}}}commentEx")
        if elem.get(f"{{{w15}}}paraId") == para1
    ]
    assert parents == [para0]

    # Reply to non-existent parent returns error
    _, bad_parent_msg = comment_mod.add_comment(str(unpacked), 2, "Orphan", parent_id=999)
    assert "Error: Parent comment 999 not found" in bad_parent_msg

    # Missing word/ dir returns error
    _, missing_msg = comment_mod.add_comment(str(tmp_path / "missing"), 0, "Hi")
    assert "Error:" in missing_msg

    # Insert matching comment markers into document.xml and validate the whole DOCX
    doc_xml = word / "document.xml"
    doc_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n'
        "  <w:body>\n"
        "    <w:p>\n"
        '      <w:commentRangeStart w:id="0"/><w:commentRangeStart w:id="1"/>\n'
        "      <w:r><w:t>Hello from example.com</w:t></w:r>\n"
        '      <w:commentRangeEnd w:id="1"/><w:commentRangeEnd w:id="0"/>\n'
        '      <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="0"/></w:r>\n'
        '      <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="1"/></w:r>\n'
        "    </w:p>\n"
        "  </w:body>\n"
        "</w:document>\n",
        encoding="utf-8",
    )
    assert DOCXSchemaValidator(unpacked).validate() is True


def test_comment_cli_outputs_markers(tmp_path: Path):
    unpacked = make_minimal_unpacked_docx(tmp_path / "cli_doc")

    proc_c = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "comment.py"), str(unpacked), "0", "First note"],
        capture_output=True,
        text=True,
        env=subprocess_env(),
    )
    assert proc_c.returncode == 0
    assert '<w:commentRangeStart w:id="0"/>' in proc_c.stdout

    proc_r = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "comment.py"),
            str(unpacked),
            "1",
            "Reply note",
            "--parent",
            "0",
        ],
        capture_output=True,
        text=True,
        env=subprocess_env(),
    )
    assert proc_r.returncode == 0
    assert "Nest markers inside parent 0" in proc_r.stdout


def test_soffice_env_and_run_soffice_with_fake_binary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Without shim
    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)
    env_plain = soffice_mod.get_soffice_env()
    assert env_plain["SAL_USE_VCLPLUGIN"] == "svp"

    # With shim enabled
    fake_so = tmp_path / "fake_shim.so"
    fake_so.write_bytes(b"")
    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: True)
    monkeypatch.setattr(soffice_mod, "_ensure_shim", lambda: fake_so)
    env_shimmed = soffice_mod.get_soffice_env()
    assert env_shimmed["LD_PRELOAD"] == str(fake_so)

    # run_soffice invokes fake soffice on PATH
    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)
    log_file = _make_fake_soffice(tmp_path / "bin", exit_code=0)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}")

    proc = soffice_mod.run_soffice(["--headless", "--version"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "--headless --version" in log_file.read_text(encoding="utf-8")

    # CLI execution of office/soffice.py
    cli_proc = subprocess.run(
        [sys.executable, str(OFFICE_DIR / "soffice.py"), "--version"],
        capture_output=True,
        text=True,
        env=subprocess_env({"PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}"}),
    )
    assert cli_proc.returncode == 0


def test_accept_changes_with_fake_soffice_and_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Missing input file
    _, err_missing = accept_changes_mod.accept_changes(
        str(tmp_path / "missing.docx"), str(tmp_path / "out.docx")
    )
    assert "Input file not found" in err_missing

    # Non-DOCX input file
    bad_ext = tmp_path / "notes.txt"
    bad_ext.write_text("hi", encoding="utf-8")
    _, err_ext = accept_changes_mod.accept_changes(str(bad_ext), str(tmp_path / "out.docx"))
    assert "not a DOCX file" in err_ext

    # CLI exits 1 on error
    cli_err = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "accept_changes.py"), str(bad_ext), str(tmp_path / "out.docx")],
        capture_output=True,
        text=True,
        env=subprocess_env(),
    )
    assert cli_err.returncode == 1
    assert "Error:" in cli_err.stdout

    # Happy path with fake soffice and isolated profile dir
    src_dir = make_minimal_unpacked_docx(tmp_path / "src")
    in_docx = pack_dir_to_zip(src_dir, tmp_path / "in.docx")
    out_docx = tmp_path / "out" / "clean.docx"

    profile_dir = tmp_path / "lo_profile"
    macro_dir = profile_dir / "user" / "basic" / "Standard"
    monkeypatch.setattr(accept_changes_mod, "LIBREOFFICE_PROFILE", str(profile_dir))
    monkeypatch.setattr(accept_changes_mod, "MACRO_DIR", str(macro_dir))
    monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)

    log_file = _make_fake_soffice(tmp_path / "bin_ok", exit_code=0)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin_ok'}{os.pathsep}{os.environ.get('PATH', '')}")

    _, ok_msg = accept_changes_mod.accept_changes(str(in_docx), str(out_docx))
    assert "Successfully accepted all tracked changes" in ok_msg
    assert out_docx.is_file()
    assert (macro_dir / "Module1.xba").is_file()
    assert "AcceptAllTrackedChanges" in (macro_dir / "Module1.xba").read_text(encoding="utf-8")
    assert "AcceptAllTrackedChanges" in log_file.read_text(encoding="utf-8")

    # Non-zero exit from soffice returns error
    _make_fake_soffice(tmp_path / "bin_fail", exit_code=2, stderr="macro failed")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin_fail'}{os.pathsep}{os.environ.get('PATH', '')}")
    _, fail_msg = accept_changes_mod.accept_changes(str(in_docx), str(tmp_path / "fail.docx"))
    assert "LibreOffice failed" in fail_msg
    assert "macro failed" in fail_msg
