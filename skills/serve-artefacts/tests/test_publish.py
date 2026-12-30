"""Offline tests for scripts/publish.py."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PUBLISH_SCRIPT = HERE.parent / "scripts" / "publish.py"


def load_publish():
    spec = importlib.util.spec_from_file_location("publish", PUBLISH_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


publish = load_publish()


class TestSlug:
    def test_sanitizes_spaces_and_special_chars(self):
        assert publish.slug("My Project / feature#1!") == "My-Project-feature-1"

    def test_strips_leading_and_trailing_dots_and_dashes(self):
        assert publish.slug("..--report.html--..") == "report.html"

    def test_empty_or_punctuation_only_falls_back_to_x(self):
        assert publish.slug("///...") == "x"
        assert publish.slug("") == "x"


class TestSystemEndpoint:
    def test_valid_conf_and_answering_port(self, tmp_path):
        conf = tmp_path / "agent-skills.conf"
        conf.write_text("server {\n  listen 80 default_server;\n  location /r/ {}\n}\n")
        eps = publish.system_endpoint(str(conf), host="myhost", probe=lambda p: p == "80")
        assert eps == [("url", "myhost", "80")]

    def test_missing_conf_returns_empty(self, tmp_path):
        assert publish.system_endpoint(str(tmp_path / "nope.conf"), host="h", probe=lambda p: True) == []

    def test_conf_without_location_r_returns_empty(self, tmp_path):
        conf = tmp_path / "agent-skills.conf"
        conf.write_text("server {\n  listen 80 default_server;\n}\n")
        assert publish.system_endpoint(str(conf), host="h", probe=lambda p: True) == []

    def test_unanswering_port_returns_empty(self, tmp_path):
        conf = tmp_path / "agent-skills.conf"
        conf.write_text("server {\n  listen 80 default_server;\n  location /r/ {}\n}\n")
        assert publish.system_endpoint(str(conf), host="h", probe=lambda p: False) == []


class TestEndpoints:
    def test_discovers_user_nginx_instances_from_xdg_runtime_dir(self, tmp_path, monkeypatch):
        monkeypatch.setattr(publish, "system_endpoint", lambda: [])
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))

        p_dir = tmp_path / "agent-skills" / "understand-server" / "parallels"
        t_dir = tmp_path / "agent-skills" / "understand-server" / "tailnet"
        ignored_dir = tmp_path / "agent-skills" / "understand-server" / "other"
        for d in (p_dir, t_dir, ignored_dir):
            d.mkdir(parents=True)

        (p_dir / "nginx.conf").write_text("server { listen 10.0.0.3:8787; location /r/ {} }")
        (t_dir / "nginx.conf").write_text("server { listen 100.64.0.1:8787; location /r/ {} }")
        (ignored_dir / "nginx.conf").write_text("server { listen 127.0.0.1:9999; location /other/ {} }")

        assert publish.endpoints() == [
            ("parallels", "10.0.0.3", "8787"),
            ("tailnet", "100.64.0.1", "8787"),
        ]

    def test_prefers_system_endpoint_over_user_instances(self, tmp_path, monkeypatch):
        conf = tmp_path / "system.conf"
        conf.write_text("server {\n  listen 80 default_server;\n  location /r/ {}\n}\n")
        monkeypatch.setattr(publish, "SYSTEM_CONF", str(conf))
        monkeypatch.setattr(publish, "system_endpoint", lambda: [("url", "box", "80")])
        assert publish.endpoints() == [("url", "box", "80")]


class TestMainPublish:
    def _run_main(self, argv, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["publish.py", *argv])
        publish.main()
        return capsys.readouterr()

    def test_exits_nonzero_when_no_report_server_running(self, tmp_path, monkeypatch):
        f = tmp_path / "notes.md"
        f.write_text("# hi\n")
        monkeypatch.setattr(publish, "endpoints", lambda: [])
        monkeypatch.setattr(publish, "ROOT", str(tmp_path / "cache"))
        monkeypatch.setattr(sys, "argv", ["publish.py", "--name", "demo", str(f)])

        with pytest.raises(SystemExit) as exc:
            publish.main()
        assert "no running report server found" in str(exc.value)

    def test_copies_allowed_files_generates_index_and_prints_urls(self, tmp_path, monkeypatch, capsys):
        src = tmp_path / "src"
        src.mkdir()
        img = src / "diagram.svg"
        img.write_text("<svg></svg>")
        doc = src / "report.md"
        doc.write_text("# Report\n")

        cache_root = tmp_path / "cache"
        monkeypatch.setattr(publish, "ROOT", str(cache_root))
        monkeypatch.setattr(
            publish,
            "endpoints",
            lambda: [("parallels", "10.0.0.3", "8787"), ("url", "myhost", "80")],
        )

        out, err = self._run_main(
            ["--name", "proj/wt 1", "--title", "My <Title>", str(img), str(doc)],
            monkeypatch,
            capsys,
        )

        dest = cache_root / "po" / "proj-wt-1"
        assert (dest / "diagram.svg").read_text() == "<svg></svg>"
        assert (dest / "report.md").read_text() == "# Report\n"

        index_html = (dest / "index.html").read_text()
        assert "My &lt;Title&gt;" in index_html
        assert '<img src="diagram.svg"' in index_html
        assert '<a href="report.md">report.md</a>' in index_html
        assert '<img src="report.md"' not in index_html

        assert err == ""
        assert "published 2 file(s)" in out
        assert "parallels  http://10.0.0.3:8787/r/po/proj-wt-1/" in out
        assert "http://myhost/r/po/proj-wt-1/" in out
        assert ":80" not in out

    def test_skips_symlinks_directories_and_disallowed_extensions(self, tmp_path, monkeypatch, capsys):
        src = tmp_path / "src"
        src.mkdir()
        good = src / "ok.txt"
        good.write_text("hello")
        bad_ext = src / "secret.py"
        bad_ext.write_text("print(1)")
        link = src / "link.txt"
        link.symlink_to(good)
        subdir = src / "folder"
        subdir.mkdir()

        cache_root = tmp_path / "cache"
        monkeypatch.setattr(publish, "ROOT", str(cache_root))
        monkeypatch.setattr(publish, "endpoints", lambda: [("url", "box", "80")])

        out, err = self._run_main(
            ["--name", "filter-test", str(good), str(bad_ext), str(link), str(subdir)],
            monkeypatch,
            capsys,
        )

        dest = cache_root / "po" / "filter-test"
        assert sorted(os.listdir(dest)) == ["index.html", "ok.txt"]
        assert "published 1 file(s)" in out
        assert "skip (type not allowed)" in err
        assert "skip (not a regular file)" in err

    def test_preserves_caller_supplied_index_html_and_removes_stale_files(self, tmp_path, monkeypatch, capsys):
        cache_root = tmp_path / "cache"
        dest = cache_root / "po" / "site"
        dest.mkdir(parents=True)
        (dest / "stale.txt").write_text("old")

        src = tmp_path / "src"
        src.mkdir()
        custom_index = src / "index.html"
        custom_index.write_text("<h1>Custom Landing</h1>")

        monkeypatch.setattr(publish, "ROOT", str(cache_root))
        monkeypatch.setattr(publish, "endpoints", lambda: [("url", "box", "80")])

        self._run_main(["--name", "site", str(custom_index)], monkeypatch, capsys)

        assert (dest / "index.html").read_text() == "<h1>Custom Landing</h1>"
        assert not (dest / "stale.txt").exists()


class TestPublishCli:
    def test_cli_missing_name_exits_with_usage_error(self):
        res = subprocess.run(
            [sys.executable, str(PUBLISH_SCRIPT)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert res.returncode == 2
        assert "--name" in res.stderr

    def test_cli_publishes_via_subprocess_with_fake_xdg_server(self, tmp_path):
        fake_home = tmp_path / "home"
        fake_home.mkdir()
        fake_run = tmp_path / "run"
        conf_dir = fake_run / "agent-skills" / "understand-server" / "local"
        conf_dir.mkdir(parents=True)
        (conf_dir / "nginx.conf").write_text("server { listen 127.0.0.1:8787; location /r/ {} }")

        sample = tmp_path / "hello.html"
        sample.write_text("<p>hello</p>")

        env = dict(os.environ)
        env["HOME"] = str(fake_home)
        env["XDG_RUNTIME_DIR"] = str(fake_run)

        res = subprocess.run(
            [sys.executable, str(PUBLISH_SCRIPT), "--name", "cli-smoke", str(sample)],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
        )
        assert res.returncode == 0, res.stderr
        assert "published 1 file(s)" in res.stdout
        assert "/r/po/cli-smoke/hello.html" in res.stdout
        dest = fake_home / ".cache" / "agent-skills" / "po" / "cli-smoke"
        assert (dest / "hello.html").read_text() == "<p>hello</p>"
        assert (dest / "index.html").is_file()
