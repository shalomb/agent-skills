"""Shared fixtures and dependency bootstrap for docx-word-processor tests."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
OFFICE_DIR = SCRIPTS_DIR / "office"

_EXTRA_SITE_PATHS: list[str] = []


def _ensure_xml_deps() -> list[str]:
    """Ensure defusedxml and lxml are importable in-process without network access."""
    needed = ("defusedxml", "lxml")
    if all(importlib.util.find_spec(pkg) is not None for pkg in needed):
        return []

    found_paths: list[str] = []
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    uv = shutil.which("uv")
    candidates: list[list[str]] = []
    if uv:
        candidates.append(
            [
                uv,
                "run",
                "--offline",
                "--quiet",
                "--python",
                py_ver,
                "--with",
                "defusedxml",
                "--with",
                "lxml",
                "python",
                "-c",
                "import defusedxml, lxml, pathlib; "
                "print(pathlib.Path(defusedxml.__file__).resolve().parent.parent); "
                "print(pathlib.Path(lxml.__file__).resolve().parent.parent)",
            ]
        )
    sys_py = shutil.which("python3")
    if sys_py:
        candidates.append(
            [
                sys_py,
                "-c",
                "import defusedxml, lxml, pathlib; "
                "print(pathlib.Path(defusedxml.__file__).resolve().parent.parent); "
                "print(pathlib.Path(lxml.__file__).resolve().parent.parent)",
            ]
        )

    for cmd in candidates:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode != 0:
            continue
        for line in proc.stdout.splitlines():
            p = line.strip()
            if p and Path(p).is_dir() and p not in sys.path:
                sys.path.append(p)
                found_paths.append(p)
        if all(importlib.util.find_spec(pkg) is not None for pkg in needed):
            break

    return found_paths


_EXTRA_SITE_PATHS = _ensure_xml_deps()

for _p in (str(SCRIPTS_DIR), str(OFFICE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def subprocess_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Build an offline environment for running scripts via sys.executable."""
    env = os.environ.copy()
    py_paths = [str(SCRIPTS_DIR), str(OFFICE_DIR), *_EXTRA_SITE_PATHS]
    if env.get("PYTHONPATH"):
        py_paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(py_paths)
    if extra:
        env.update(extra)
    return env


MINIMAL_CONTENT_TYPES_DOCX = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""

MINIMAL_ROOT_RELS_DOCX = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

MINIMAL_DOC_RELS = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
</Relationships>
"""

MINIMAL_DOCUMENT_BODY = """\
    <w:p>
      <w:r>
        <w:t>Hello from example.com</w:t>
      </w:r>
    </w:p>"""


def make_document_xml(body_xml: str = MINIMAL_DOCUMENT_BODY) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:document '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml" '
        'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid" '
        'mc:Ignorable="w14 w15 w16cid">\n'
        "  <w:body>\n"
        f"{body_xml}\n"
        "  </w:body>\n"
        "</w:document>\n"
    )


def make_minimal_unpacked_docx(
    dest: Path,
    body_xml: str = MINIMAL_DOCUMENT_BODY,
    extra_files: dict[str, str | bytes] | None = None,
) -> Path:
    """Create a valid minimal unpacked DOCX directory."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "_rels").mkdir(exist_ok=True)
    (dest / "word" / "_rels").mkdir(parents=True, exist_ok=True)

    (dest / "[Content_Types].xml").write_text(MINIMAL_CONTENT_TYPES_DOCX, encoding="utf-8")
    (dest / "_rels" / ".rels").write_text(MINIMAL_ROOT_RELS_DOCX, encoding="utf-8")
    (dest / "word" / "document.xml").write_text(make_document_xml(body_xml), encoding="utf-8")
    (dest / "word" / "_rels" / "document.xml.rels").write_text(MINIMAL_DOC_RELS, encoding="utf-8")

    if extra_files:
        for rel_path, content in extra_files.items():
            target = dest / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")

    return dest


def pack_dir_to_zip(src_dir: Path, out_file: Path) -> Path:
    """Zip an unpacked Office directory into a .docx/.pptx archive."""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_file, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(src_dir.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(src_dir))
    return out_file
