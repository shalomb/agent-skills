"""Offline tests for scripts/auth.py."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

HERE = Path(__file__).resolve().parent
AUTH_SCRIPT = HERE.parent / "scripts" / "auth.py"


def load_auth():
    spec = importlib.util.spec_from_file_location("video_transcript_auth", AUTH_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


auth = load_auth()


def _response(status_code: int, json_body=None, text: str = "", url: str = "https://example.com/api"):
    req = httpx.Request("POST", url)
    if json_body is not None:
        return httpx.Response(status_code, json=json_body, request=req)
    return httpx.Response(status_code, text=text, request=req)


def test_register_success_prints_token_and_verify_hint(monkeypatch, capsys):
    captured = {}

    def fake_post(url, json=None, **kwargs):
        captured["url"] = url
        captured["json"] = json
        return _response(200, json_body={"token": "tok-example-123"}, url=url)

    monkeypatch.setattr(auth.httpx, "post", fake_post)
    auth.register("user@example.com")

    out = capsys.readouterr().out
    assert captured["url"].endswith("/auth/register")
    assert captured["json"] == {"email": "user@example.com"}
    assert "tok-example-123" in out
    assert "verify --token tok-example-123" in out


def test_register_missing_token_exits_one(monkeypatch, capsys):
    monkeypatch.setattr(auth.httpx, "post", lambda url, **kw: _response(200, json_body={}, url=url))

    with pytest.raises(SystemExit) as exc:
        auth.register("user@example.com")
    assert exc.value.code == 1
    assert "No token received" in capsys.readouterr().out


def test_register_http_error_exits_one(monkeypatch, capsys):
    monkeypatch.setattr(
        auth.httpx,
        "post",
        lambda url, **kw: _response(400, text="invalid email", url=url),
    )

    with pytest.raises(SystemExit) as exc:
        auth.register("bad@example.com")
    assert exc.value.code == 1
    assert "Registration failed: invalid email" in capsys.readouterr().out


def test_verify_success_saves_api_key_to_dotenv(monkeypatch, tmp_path, capsys):
    dotenv_file = tmp_path / ".env"
    monkeypatch.setattr(auth, "DOTENV_PATH", dotenv_file)
    captured = {}

    def fake_post(url, json=None, **kwargs):
        captured["url"] = url
        captured["json"] = json
        return _response(200, json_body={"api_key": "sk-test-example-key"}, url=url)

    monkeypatch.setattr(auth.httpx, "post", fake_post)
    auth.verify("tok-example-123", "654321")

    out = capsys.readouterr().out
    assert captured["url"].endswith("/auth/verify")
    assert captured["json"] == {"token": "tok-example-123", "otp": "654321"}
    assert "Success! API key saved" in out
    assert dotenv_file.exists()
    assert "TRANSCRIPT_API_KEY" in dotenv_file.read_text(encoding="utf-8")
    assert "sk-test-example-key" in dotenv_file.read_text(encoding="utf-8")


def test_verify_missing_api_key_exits_one(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(auth, "DOTENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(auth.httpx, "post", lambda url, **kw: _response(200, json_body={}, url=url))

    with pytest.raises(SystemExit) as exc:
        auth.verify("tok-example-123", "000000")
    assert exc.value.code == 1
    assert "No API key received" in capsys.readouterr().out


def test_verify_http_error_exits_one(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(auth, "DOTENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(
        auth.httpx,
        "post",
        lambda url, **kw: _response(401, text="invalid otp", url=url),
    )

    with pytest.raises(SystemExit) as exc:
        auth.verify("tok-example-123", "000000")
    assert exc.value.code == 1
    assert "Verification failed: invalid otp" in capsys.readouterr().out


def test_cli_help_lists_register_and_verify():
    res = subprocess.run(
        [sys.executable, str(AUTH_SCRIPT), "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert res.returncode == 0, res.stderr
    assert "register" in res.stdout
    assert "verify" in res.stdout
