"""Offline tests for scripts/transcribe.py."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

HERE = Path(__file__).resolve().parent
TRANSCRIBE_SCRIPT = HERE.parent / "scripts" / "transcribe.py"


def load_transcribe():
    spec = importlib.util.spec_from_file_location("video_transcript_transcribe", TRANSCRIBE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


transcribe_mod = load_transcribe()


def _response(status_code: int, json_body=None, text: str = "", url: str = "https://example.com/api"):
    req = httpx.Request("GET", url)
    if json_body is not None:
        return httpx.Response(status_code, json=json_body, request=req)
    return httpx.Response(status_code, text=text, request=req)


def test_transcribe_missing_api_key_exits_one(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(transcribe_mod, "DOTENV_PATH", tmp_path / ".env")
    monkeypatch.delenv("TRANSCRIPT_API_KEY", raising=False)

    with pytest.raises(SystemExit) as exc:
        transcribe_mod.transcribe("https://example.com/watch?v=abc123XYZ00")
    assert exc.value.code == 1
    assert "TRANSCRIPT_API_KEY not found" in capsys.readouterr().out


def test_transcribe_json_format_loads_key_from_dotenv(monkeypatch, tmp_path, capsys):
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text("TRANSCRIPT_API_KEY=sk-dotenv-example\n", encoding="utf-8")
    monkeypatch.setattr(transcribe_mod, "DOTENV_PATH", dotenv_file)
    monkeypatch.delenv("TRANSCRIPT_API_KEY", raising=False)

    captured = {}

    def fake_get(url, headers=None, params=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["params"] = params
        captured["timeout"] = timeout
        return _response(
            200,
            json_body={
                "video_id": "abc123XYZ00",
                "transcript": [{"start": 0.0, "text": "Hello world"}],
            },
            url=url,
        )

    monkeypatch.setattr(transcribe_mod.httpx, "get", fake_get)
    transcribe_mod.transcribe("https://example.com/watch?v=abc123XYZ00")

    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert parsed["video_id"] == "abc123XYZ00"
    assert parsed["transcript"][0]["text"] == "Hello world"
    assert captured["headers"] == {"Authorization": "Bearer sk-dotenv-example"}
    assert captured["params"] == {
        "video_url": "https://example.com/watch?v=abc123XYZ00",
        "format": "json",
        "include_timestamp": "true",
        "send_metadata": "true",
    }
    assert captured["timeout"] == 60.0


def test_transcribe_text_format_without_timestamps_or_metadata(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(transcribe_mod, "DOTENV_PATH", tmp_path / ".env")
    monkeypatch.setenv("TRANSCRIPT_API_KEY", "sk-env-example")

    captured = {}

    def fake_get(url, headers=None, params=None, timeout=None):
        captured["params"] = params
        return _response(200, text="Plain transcript line one.\nLine two.", url=url)

    monkeypatch.setattr(transcribe_mod.httpx, "get", fake_get)
    transcribe_mod.transcribe(
        "abc123XYZ00",
        fmt="text",
        include_timestamp=False,
        send_metadata=False,
    )

    out = capsys.readouterr().out
    assert "Plain transcript line one." in out
    assert captured["params"] == {
        "video_url": "abc123XYZ00",
        "format": "text",
        "include_timestamp": "false",
        "send_metadata": "false",
    }


def test_transcribe_http_status_error_exits_one(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(transcribe_mod, "DOTENV_PATH", tmp_path / ".env")
    monkeypatch.setenv("TRANSCRIPT_API_KEY", "sk-env-example")
    monkeypatch.setattr(
        transcribe_mod.httpx,
        "get",
        lambda url, **kw: _response(404, text="video not found", url=url),
    )

    with pytest.raises(SystemExit) as exc:
        transcribe_mod.transcribe("abc123XYZ00")
    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "Status 404" in out
    assert "video not found" in out


def test_transcribe_timeout_exits_one(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(transcribe_mod, "DOTENV_PATH", tmp_path / ".env")
    monkeypatch.setenv("TRANSCRIPT_API_KEY", "sk-env-example")

    def raise_timeout(url, **kw):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(transcribe_mod.httpx, "get", raise_timeout)

    with pytest.raises(SystemExit) as exc:
        transcribe_mod.transcribe("abc123XYZ00")
    assert exc.value.code == 1
    assert "timed out" in capsys.readouterr().out


def test_cli_help_and_missing_key_error():
    res_help = subprocess.run(
        [sys.executable, str(TRANSCRIBE_SCRIPT), "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert res_help.returncode == 0, res_help.stderr
    assert "--format" in res_help.stdout
    assert "--no-timestamps" in res_help.stdout
    assert "--no-metadata" in res_help.stdout

    env = {k: v for k, v in os.environ.items() if k != "TRANSCRIPT_API_KEY"}
    res_no_key = subprocess.run(
        [sys.executable, str(TRANSCRIBE_SCRIPT), "abc123XYZ00"],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )
    assert res_no_key.returncode == 1
    assert "TRANSCRIPT_API_KEY not found" in res_no_key.stdout
