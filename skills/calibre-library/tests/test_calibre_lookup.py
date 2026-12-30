"""Offline tests for scripts/calibre-lookup."""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "calibre-lookup"

SCHEMA_SQL = """
CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    sort TEXT NOT NULL,
    path TEXT NOT NULL,
    pubdate TEXT
);
CREATE TABLE authors (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE books_authors_link (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    author INTEGER NOT NULL
);
CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE books_tags_link (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    tag INTEGER NOT NULL
);
CREATE TABLE series (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE books_series_link (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    series INTEGER NOT NULL
);
CREATE TABLE publishers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE books_publishers_link (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    publisher INTEGER NOT NULL
);
CREATE TABLE identifiers (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    type TEXT NOT NULL,
    val TEXT NOT NULL
);
CREATE TABLE comments (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    text TEXT NOT NULL
);
CREATE TABLE data (
    id INTEGER PRIMARY KEY,
    book INTEGER NOT NULL,
    format TEXT NOT NULL,
    name TEXT NOT NULL
);
"""


def run_lookup(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = dict(os.environ)
    merged_env.pop("CALIBRE_LIBRARY", None)
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=merged_env,
    )


@pytest.fixture()
def sample_library(tmp_path: Path) -> Path:
    """Create a realistic temporary Calibre library with metadata.db."""
    lib = tmp_path / "Calibre Library"
    lib.mkdir()
    db_path = lib / "metadata.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA_SQL)

        conn.executemany(
            "INSERT INTO books (id, title, sort, path, pubdate) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    1,
                    "The Linux Command Line",
                    "Linux Command Line, The",
                    "William Shotts/The Linux Command Line (1)",
                    "2019-03-07 00:00:00+00:00",
                ),
                (
                    2,
                    "The Republic",
                    "Republic, The",
                    "Plato/The Republic (2)",
                    "0101-01-01T00:00:00+00:00",
                ),
                (
                    3,
                    "100% Pure_SQL & Wildcards",
                    "100% Pure_SQL & Wildcards",
                    "Ada Lovelace/100 Pure SQL (3)",
                    None,
                ),
            ],
        )

        conn.executemany(
            "INSERT INTO authors (id, name) VALUES (?, ?)",
            [
                (1, "William Shotts"),
                (2, "Plato"),
                (3, "Benjamin Jowett"),
                (4, "Ada Lovelace"),
            ],
        )
        conn.executemany(
            "INSERT INTO books_authors_link (id, book, author) VALUES (?, ?, ?)",
            [
                (1, 1, 1),
                (2, 2, 2),
                (3, 2, 3),
                (4, 3, 4),
            ],
        )

        conn.executemany(
            "INSERT INTO tags (id, name) VALUES (?, ?)",
            [
                (1, "Linux"),
                (2, "Shell"),
                (3, "Philosophy"),
                (4, "Classics"),
            ],
        )
        conn.executemany(
            "INSERT INTO books_tags_link (id, book, tag) VALUES (?, ?, ?)",
            [
                (1, 1, 1),
                (2, 1, 2),
                (3, 2, 3),
                (4, 2, 4),
            ],
        )

        conn.execute("INSERT INTO series (id, name) VALUES (1, 'No Starch Classics')")
        conn.execute("INSERT INTO books_series_link (id, book, series) VALUES (1, 1, 1)")

        conn.executemany(
            "INSERT INTO publishers (id, name) VALUES (?, ?)",
            [
                (1, "No Starch Press"),
                (2, "Penguin Classics"),
            ],
        )
        conn.executemany(
            "INSERT INTO books_publishers_link (id, book, publisher) VALUES (?, ?, ?)",
            [
                (1, 1, 1),
                (2, 2, 2),
            ],
        )

        conn.executemany(
            "INSERT INTO identifiers (id, book, type, val) VALUES (?, ?, ?, ?)",
            [
                (1, 1, "isbn", "978-1-59327-952-3"),
                (2, 2, "isbn", "9780140455113"),
            ],
        )

        conn.executemany(
            "INSERT INTO comments (id, book, text) VALUES (?, ?, ?)",
            [
                (1, 1, "<p>A complete introduction to bash and shell scripting.</p>"),
                (2, 2, "<p>Socratic dialogue concerning justice and the ideal city-state.</p>"),
            ],
        )

        conn.executemany(
            "INSERT INTO data (id, book, format, name) VALUES (?, ?, ?, ?)",
            [
                (1, 1, "PDF", "The Linux Command Line - William Shotts"),
                (2, 1, "EPUB", "The Linux Command Line - William Shotts"),
                (3, 2, "EPUB", "The Republic - Plato"),
            ],
        )
        conn.commit()
    finally:
        conn.close()
    return lib


def test_default_tsv_output_and_sort_order(sample_library: Path) -> None:
    res = run_lookup("--library", str(sample_library))
    assert res.returncode == 0
    lines = res.stdout.strip().splitlines()
    assert len(lines) == 3
    # Ordered by books.sort: "100%...", "Linux...", "Republic..."
    assert lines[0].startswith("3\t100% Pure_SQL & Wildcards\tAda Lovelace\t\t")
    assert lines[1] == "1\tThe Linux Command Line\tWilliam Shotts\tEPUB,PDF\tLinux, Shell"
    assert lines[2] == "2\tThe Republic\tPlato, Benjamin Jowett\tEPUB\tClassics, Philosophy"


def test_env_var_library_resolution(sample_library: Path) -> None:
    res = run_lookup("plato", env={"CALIBRE_LIBRARY": str(sample_library)})
    assert res.returncode == 0
    assert "The Republic" in res.stdout


def test_missing_library_returns_exit_2(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    res = run_lookup("--library", str(missing), "linux")
    assert res.returncode == 2
    assert "no metadata.db" in res.stderr
    assert res.stdout == ""


def test_free_text_and_semantics_and_no_match(sample_library: Path) -> None:
    # Matches across title + topic (comments)
    res = run_lookup("--library", str(sample_library), "linux", "bash")
    assert res.returncode == 0
    assert len(res.stdout.strip().splitlines()) == 1
    assert "The Linux Command Line" in res.stdout

    # Terms that match different books yield no match -> exit 1
    miss = run_lookup("--library", str(sample_library), "linux", "justice")
    assert miss.returncode == 1
    assert miss.stdout == ""


@pytest.mark.parametrize(
    ("query", "expected_ids"),
    [
        (["title:republic"], [2]),
        (["author:plato"], [2]),
        (["authors:jowett"], [2]),
        (["AUTHOR:shotts"], [1]),
        (["tag:philosophy"], [2]),
        (["tags:shell"], [1]),
        (["series:no starch"], [1]),
        (["publisher:penguin"], [2]),
        (["isbn:9781593279523"], [1]),
        (["isbns:978-0-14045511-3"], [2]),
        (["topic:justice"], [2]),
        (["comments:scripting"], [1]),
        (["id:3"], [3]),
    ],
)
def test_fielded_queries_and_aliases(
    sample_library: Path, query: list[str], expected_ids: list[int]
) -> None:
    res = run_lookup("--library", str(sample_library), "--json", *query)
    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert [book["id"] for book in data] == expected_ids


def test_unknown_field_returns_exit_2(sample_library: Path) -> None:
    res = run_lookup("--library", str(sample_library), "bogus:value")
    assert res.returncode == 2
    assert "unknown field 'bogus'" in res.stderr


def test_like_wildcards_are_escaped(sample_library: Path) -> None:
    # '%' and '_' must match literally, not as SQL wildcards
    res_pct = run_lookup("--library", str(sample_library), "--json", "title:100%")
    assert res_pct.returncode == 0
    assert [b["id"] for b in json.loads(res_pct.stdout)] == [3]

    res_underscore = run_lookup("--library", str(sample_library), "--json", "title:Pure_SQL")
    assert res_underscore.returncode == 0
    assert [b["id"] for b in json.loads(res_underscore.stdout)] == [3]

    res_miss = run_lookup("--library", str(sample_library), "title:The_Republic")
    assert res_miss.returncode == 1


def test_json_output_fields_and_pubdate_normalization(sample_library: Path) -> None:
    res = run_lookup("--library", str(sample_library), "--json")
    assert res.returncode == 0
    books = {b["id"]: b for b in json.loads(res.stdout)}

    linux = books[1]
    assert linux["title"] == "The Linux Command Line"
    assert linux["authors"] == ["William Shotts"]
    assert linux["tags"] == ["Linux", "Shell"]
    assert linux["series"] == ["No Starch Classics"]
    assert linux["publisher"] == ["No Starch Press"]
    assert linux["isbn"] == "978-1-59327-952-3"
    assert linux["pubdate"] == "2019-03-07"
    assert linux["formats"] == ["EPUB", "PDF"]
    assert linux["files"] == [
        str(sample_library / "William Shotts/The Linux Command Line (1)/The Linux Command Line - William Shotts.epub"),
        str(sample_library / "William Shotts/The Linux Command Line (1)/The Linux Command Line - William Shotts.pdf"),
    ]

    # Calibre's 0101-01-01 placeholder date must normalize to None
    republic = books[2]
    assert republic["pubdate"] is None
    assert republic["authors"] == ["Plato", "Benjamin Jowett"]

    # Book with no files
    wild = books[3]
    assert wild["pubdate"] is None
    assert wild["isbn"] is None
    assert wild["formats"] == []
    assert wild["files"] == []


def test_paths_and_limit_flags(sample_library: Path) -> None:
    res = run_lookup("--library", str(sample_library), "--paths")
    assert res.returncode == 0
    paths = res.stdout.strip().splitlines()
    # Book 3 has no files and must not emit a blank line
    assert len(paths) == 3
    assert paths[0].endswith(".epub")
    assert paths[1].endswith(".pdf")
    assert paths[2].endswith("The Republic - Plato.epub")

    limited = run_lookup("--library", str(sample_library), "--json", "-n", "2")
    assert limited.returncode == 0
    assert len(json.loads(limited.stdout)) == 2


def test_read_only_database_is_not_modified(sample_library: Path) -> None:
    db_path = sample_library / "metadata.db"
    before_bytes = db_path.read_bytes()
    db_path.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    try:
        res = run_lookup("--library", str(sample_library), "plato")
        assert res.returncode == 0
        assert "The Republic" in res.stdout
        assert db_path.read_bytes() == before_bytes
        # No WAL/SHM/journal sidecar files created
        assert sorted(p.name for p in sample_library.iterdir()) == ["metadata.db"]
    finally:
        db_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
