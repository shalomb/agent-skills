"""Shared pytest fixtures and offline dependency bootstrap for xlsx-spreadsheet-processor tests."""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
OFFICE_DIR = SCRIPTS_DIR / "office"

for _p in (str(SCRIPTS_DIR), str(OFFICE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _ensure_xml_deps() -> None:
    """Make defusedxml and lxml importable offline when running under minimal uv pytest envs."""
    missing = []
    for mod in ("defusedxml", "lxml"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if not missing:
        return

    uv = shutil.which("uv")
    if uv:
        cmd = [
            uv,
            "run",
            "--offline",
            "--quiet",
            "--with",
            "defusedxml",
            "--with",
            "lxml",
            "python",
            "-c",
            (
                "import defusedxml, lxml, pathlib; "
                "print(pathlib.Path(defusedxml.__file__).parent.parent); "
                "print(pathlib.Path(lxml.__file__).parent.parent)"
            ),
        ]
        try:
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
            for line in out.splitlines():
                p = line.strip()
                if p and p not in sys.path:
                    sys.path.append(p)
        except Exception:
            pass


_ensure_xml_deps()


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"


def zip_dir(source_dir: Path, dest_file: Path) -> Path:
    """Create a ZIP archive from all files under source_dir."""
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_file, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(source_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, file_path.relative_to(source_dir))
    return dest_file


def build_minimal_docx_dir(root: Path, body_xml: str | None = None) -> Path:
    """Create a minimal valid OOXML unpacked DOCX directory."""
    if body_xml is None:
        body_xml = "<w:p><w:r><w:t>Hello world</w:t></w:r></w:p>"

    (root / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "word").mkdir(parents=True, exist_ok=True)

    (root / "[Content_Types].xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Types xmlns="{CT_NS}">\n'
        f'  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        f'  <Default Extension="xml" ContentType="application/xml"/>\n'
        f'  <Override PartName="/word/document.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>\n'
        f"</Types>\n",
        encoding="utf-8",
    )
    (root / "_rels" / ".rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        f'Target="word/document.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "word" / "document.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<w:document xmlns:w="{W_NS}">\n'
        f"  <w:body>\n"
        f"    {body_xml}\n"
        f"  </w:body>\n"
        f"</w:document>\n",
        encoding="utf-8",
    )
    return root


def build_minimal_xlsx_dir(root: Path) -> Path:
    """Create a minimal valid OOXML unpacked XLSX directory."""
    (root / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "xl" / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "xl" / "worksheets").mkdir(parents=True, exist_ok=True)

    (root / "[Content_Types].xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Types xmlns="{CT_NS}">\n'
        f'  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        f'  <Default Extension="xml" ContentType="application/xml"/>\n'
        f'  <Override PartName="/xl/workbook.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>\n'
        f'  <Override PartName="/xl/worksheets/sheet1.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
        f"</Types>\n",
        encoding="utf-8",
    )
    (root / "_rels" / ".rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        f'Target="xl/workbook.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "xl" / "_rels" / "workbook.xml.rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet1.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "xl" / "workbook.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<workbook xmlns="{S_NS}" xmlns:r="{R_NS}">\n'
        f"  <sheets>\n"
        f'    <sheet name="Sheet1" sheetId="1" r:id="rId1"/>\n'
        f"  </sheets>\n"
        f"</workbook>\n",
        encoding="utf-8",
    )
    (root / "xl" / "worksheets" / "sheet1.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<worksheet xmlns="{S_NS}">\n'
        f"  <sheetData>\n"
        f'    <row r="1"><c r="A1"><v>42</v></c></row>\n'
        f"  </sheetData>\n"
        f"</worksheet>\n",
        encoding="utf-8",
    )
    return root


def build_minimal_pptx_dir(root: Path) -> Path:
    """Create a minimal valid OOXML unpacked PPTX directory."""
    (root / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "ppt" / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "ppt" / "slides" / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "ppt" / "slideLayouts" / "_rels").mkdir(parents=True, exist_ok=True)
    (root / "ppt" / "slideMasters" / "_rels").mkdir(parents=True, exist_ok=True)

    (root / "[Content_Types].xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Types xmlns="{CT_NS}">\n'
        f'  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        f'  <Default Extension="xml" ContentType="application/xml"/>\n'
        f'  <Override PartName="/ppt/presentation.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>\n'
        f'  <Override PartName="/ppt/slides/slide1.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>\n'
        f'  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>\n'
        f'  <Override PartName="/ppt/slideMasters/slideMaster1.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>\n'
        f"</Types>\n",
        encoding="utf-8",
    )
    (root / "_rels" / ".rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        f'Target="ppt/presentation.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "_rels" / "presentation.xml.rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" '
        f'Target="slideMasters/slideMaster1.xml"/>\n'
        f'  <Relationship Id="rId2" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
        f'Target="slides/slide1.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "presentation.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<p:presentation xmlns:p="{P_NS}" xmlns:r="{R_NS}">\n'
        f'  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>\n'
        f'  <p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>\n'
        f'  <p:sldSz cx="9144000" cy="6858000"/>\n'
        f'  <p:notesSz cx="6858000" cy="9144000"/>\n'
        f"</p:presentation>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "slides" / "_rels" / "slide1.xml.rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" '
        f'Target="../slideLayouts/slideLayout1.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "slides" / "slide1.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<p:sld xmlns:p="{P_NS}" xmlns:a="{A_NS}">\n'
        f"  <p:cSld>\n"
        f"    <p:spTree>\n"
        f'      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>\n'
        f"      <p:grpSpPr/>\n"
        f"    </p:spTree>\n"
        f"  </p:cSld>\n"
        f"</p:sld>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "slideLayouts" / "_rels" / "slideLayout1.xml.rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" '
        f'Target="../slideMasters/slideMaster1.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "slideLayouts" / "slideLayout1.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<p:sldLayout xmlns:p="{P_NS}" xmlns:a="{A_NS}">\n'
        f"  <p:cSld>\n"
        f"    <p:spTree>\n"
        f'      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>\n'
        f"      <p:grpSpPr/>\n"
        f"    </p:spTree>\n"
        f"  </p:cSld>\n"
        f"</p:sldLayout>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "slideMasters" / "_rels" / "slideMaster1.xml.rels").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Relationships xmlns="{REL_NS}">\n'
        f'  <Relationship Id="rId1" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" '
        f'Target="../slideLayouts/slideLayout1.xml"/>\n'
        f"</Relationships>\n",
        encoding="utf-8",
    )
    (root / "ppt" / "slideMasters" / "slideMaster1.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<p:sldMaster xmlns:p="{P_NS}" xmlns:a="{A_NS}" xmlns:r="{R_NS}">\n'
        f"  <p:cSld>\n"
        f"    <p:spTree>\n"
        f'      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>\n'
        f"      <p:grpSpPr/>\n"
        f"    </p:spTree>\n"
        f"  </p:cSld>\n"
        f'  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
        f'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>\n'
        f'  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>\n'
        f"</p:sldMaster>\n",
        encoding="utf-8",
    )
    return root


@pytest.fixture
def minimal_docx_dir(tmp_path: Path) -> Path:
    return build_minimal_docx_dir(tmp_path / "docx_unpacked")


@pytest.fixture
def minimal_xlsx_dir(tmp_path: Path) -> Path:
    return build_minimal_xlsx_dir(tmp_path / "xlsx_unpacked")


@pytest.fixture
def minimal_pptx_dir(tmp_path: Path) -> Path:
    return build_minimal_pptx_dir(tmp_path / "pptx_unpacked")
