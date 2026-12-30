"""Tests for office/soffice.py and recalc.py (fully offline, no LibreOffice required)."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import types
from pathlib import Path

import pytest

from office import soffice as soffice_mod


class _FakeCell:
    def __init__(self, coordinate: str, value):
        self.coordinate = coordinate
        self.value = value


class _FakeSheet:
    def __init__(self, rows: list[list[_FakeCell]]):
        self._rows = rows

    def iter_rows(self):
        return iter(self._rows)


class _FakeWorkbook:
    def __init__(self, sheets: dict[str, list[list[_FakeCell]]]):
        self._sheets = {name: _FakeSheet(rows) for name, rows in sheets.items()}
        self.sheetnames = list(self._sheets.keys())
        self.closed = False

    def __getitem__(self, name: str) -> _FakeSheet:
        return self._sheets[name]

    def close(self) -> None:
        self.closed = True


def _import_recalc(monkeypatch: pytest.MonkeyPatch):
    """Import recalc.py, installing a lightweight openpyxl stub if openpyxl is absent."""
    if "openpyxl" not in sys.modules:
        try:
            __import__("openpyxl")
        except ImportError:
            stub = types.ModuleType("openpyxl")
            stub.load_workbook = lambda *_a, **_kw: _FakeWorkbook({})
            monkeypatch.setitem(sys.modules, "openpyxl", stub)
    import recalc

    return recalc


class TestSoffice:
    def test_get_soffice_env_without_shim(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)
        monkeypatch.delenv("LD_PRELOAD", raising=False)
        env = soffice_mod.get_soffice_env()
        assert env["SAL_USE_VCLPLUGIN"] == "svp"
        assert "LD_PRELOAD" not in env

    def test_get_soffice_env_with_shim(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        fake_so = tmp_path / "lo_socket_shim.so"
        fake_so.write_bytes(b"ELF")
        monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: True)
        monkeypatch.setattr(soffice_mod, "_ensure_shim", lambda: fake_so)
        env = soffice_mod.get_soffice_env()
        assert env["SAL_USE_VCLPLUGIN"] == "svp"
        assert env["LD_PRELOAD"] == str(fake_so)

    def test_needs_shim_handles_oserror(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def _deny(*_a, **_kw):
            raise PermissionError("AF_UNIX blocked")

        monkeypatch.setattr(socket, "socket", _deny)
        assert soffice_mod._needs_shim() is True

    def test_run_soffice_delegates_to_subprocess(self, monkeypatch: pytest.MonkeyPatch) -> None:
        captured = {}

        def _fake_run(cmd, env=None, **kwargs):
            captured["cmd"] = cmd
            captured["env"] = env
            captured["kwargs"] = kwargs
            return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

        monkeypatch.setattr(soffice_mod, "_needs_shim", lambda: False)
        monkeypatch.setattr(soffice_mod.subprocess, "run", _fake_run)

        res = soffice_mod.run_soffice(["--version"], capture_output=True)
        assert res.returncode == 0
        assert captured["cmd"] == ["soffice", "--version"]
        assert captured["env"]["SAL_USE_VCLPLUGIN"] == "svp"
        assert captured["kwargs"] == {"capture_output": True}


class TestRecalc:
    def test_missing_file_returns_error(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        recalc_mod = _import_recalc(monkeypatch)
        result = recalc_mod.recalc(str(tmp_path / "missing.xlsx"))
        assert "error" in result
        assert "does not exist" in result["error"]

    def test_setup_libreoffice_macro_creates_module_and_is_idempotent(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        recalc_mod = _import_recalc(monkeypatch)
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setattr(recalc_mod.platform, "system", lambda: "Linux")

        calls = []

        def _fake_run(cmd, **_kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        monkeypatch.setattr(recalc_mod.subprocess, "run", _fake_run)
        monkeypatch.setattr(recalc_mod, "get_soffice_env", lambda: {"SAL_USE_VCLPLUGIN": "svp"})

        assert recalc_mod.setup_libreoffice_macro() is True
        macro_file = tmp_path / ".config/libreoffice/4/user/basic/Standard/Module1.xba"
        assert macro_file.exists()
        assert "RecalculateAndSave" in macro_file.read_text(encoding="utf-8")
        assert len(calls) == 1

        # Second call sees existing macro and skips soffice init
        assert recalc_mod.setup_libreoffice_macro() is True
        assert len(calls) == 1

    def test_recalc_success_and_formula_counting(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        recalc_mod = _import_recalc(monkeypatch)
        xlsx = tmp_path / "clean.xlsx"
        xlsx.write_bytes(b"placeholder")

        monkeypatch.setattr(recalc_mod, "setup_libreoffice_macro", lambda: True)
        monkeypatch.setattr(recalc_mod, "get_soffice_env", lambda: {"SAL_USE_VCLPLUGIN": "svp"})
        monkeypatch.setattr(
            recalc_mod.subprocess,
            "run",
            lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 0, stdout="", stderr=""),
        )

        def _fake_load(_path, data_only=False):
            if data_only:
                return _FakeWorkbook({"Sheet1": [[_FakeCell("A1", 10), _FakeCell("B1", 20)]]})
            return _FakeWorkbook(
                {"Sheet1": [[_FakeCell("A1", "=5+5"), _FakeCell("B1", "=A1*2")]]}
            )

        monkeypatch.setattr(recalc_mod, "load_workbook", _fake_load)

        res = recalc_mod.recalc(str(xlsx), timeout=5)
        assert res == {
            "status": "success",
            "total_errors": 0,
            "error_summary": {},
            "total_formulas": 2,
        }

    def test_recalc_detects_excel_errors_and_handles_soffice_failure(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        recalc_mod = _import_recalc(monkeypatch)
        xlsx = tmp_path / "broken.xlsx"
        xlsx.write_bytes(b"placeholder")

        monkeypatch.setattr(recalc_mod, "setup_libreoffice_macro", lambda: True)
        monkeypatch.setattr(recalc_mod, "get_soffice_env", lambda: {"SAL_USE_VCLPLUGIN": "svp"})

        # soffice failure returns error dict
        monkeypatch.setattr(
            recalc_mod.subprocess,
            "run",
            lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="Module1 error"),
        )
        err_res = recalc_mod.recalc(str(xlsx))
        assert err_res == {"error": "LibreOffice macro not configured properly"}

        # Exit code 124 (timeout) still inspects workbook and reports formula errors
        monkeypatch.setattr(
            recalc_mod.subprocess,
            "run",
            lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 124, stdout="", stderr=""),
        )

        def _fake_load(_path, data_only=False):
            if data_only:
                return _FakeWorkbook(
                    {
                        "Summary": [
                            [_FakeCell("A1", "#DIV/0!"), _FakeCell("B2", "#REF!")],
                            [_FakeCell("C3", "#DIV/0!"), _FakeCell("D4", "ok")],
                        ]
                    }
                )
            return _FakeWorkbook(
                {"Summary": [[_FakeCell("A1", "=1/0"), _FakeCell("B2", "=#REF!+1")]]}
            )

        monkeypatch.setattr(recalc_mod, "load_workbook", _fake_load)

        res = recalc_mod.recalc(str(xlsx))
        assert res["status"] == "errors_found"
        assert res["total_errors"] == 3
        assert res["total_formulas"] == 2
        assert res["error_summary"]["#DIV/0!"] == {
            "count": 2,
            "locations": ["Summary!A1", "Summary!C3"],
        }
        assert res["error_summary"]["#REF!"] == {
            "count": 1,
            "locations": ["Summary!B2"],
        }

    def test_has_gtimeout_and_cli_main(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        recalc_mod = _import_recalc(monkeypatch)

        def _missing(*_a, **_kw):
            raise FileNotFoundError("gtimeout")

        monkeypatch.setattr(recalc_mod.subprocess, "run", _missing)
        assert recalc_mod.has_gtimeout() is False

        # CLI with no args prints usage and exits 1
        monkeypatch.setattr(sys, "argv", ["recalc.py"])
        with pytest.raises(SystemExit) as exc:
            recalc_mod.main()
        assert exc.value.code == 1
        assert "Usage: python recalc.py" in capsys.readouterr().out

        # CLI with missing file prints JSON error
        monkeypatch.setattr(sys, "argv", ["recalc.py", str(tmp_path / "nope.xlsx"), "5"])
        recalc_mod.main()
        parsed = json.loads(capsys.readouterr().out)
        assert "error" in parsed
