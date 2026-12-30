"""Offline tests for add_slide.py, clean.py, and thumbnail.py."""

from __future__ import annotations

import importlib
import subprocess
import sys
import types
from pathlib import Path

import pytest

import add_slide
import clean
from conftest import run_script, zip_dir


# ---------------------------------------------------------------------------
# add_slide.py
# ---------------------------------------------------------------------------


def test_add_slide_parse_source_and_next_number(tmp_path: Path):
    assert add_slide.parse_source("slideLayout2.xml") == ("layout", "slideLayout2.xml")
    assert add_slide.parse_source("slide3.xml") == ("slide", None)

    slides_dir = tmp_path / "slides"
    slides_dir.mkdir()
    assert add_slide.get_next_slide_number(slides_dir) == 1

    (slides_dir / "slide1.xml").write_text("<p:sld/>", encoding="utf-8")
    (slides_dir / "slide4.xml").write_text("<p:sld/>", encoding="utf-8")
    assert add_slide.get_next_slide_number(slides_dir) == 5


def test_add_slide_create_from_layout(unpacked_pptx: Path, capsys: pytest.CaptureFixture[str]):
    add_slide.create_slide_from_layout(unpacked_pptx, "slideLayout1.xml")

    new_slide = unpacked_pptx / "ppt" / "slides" / "slide2.xml"
    new_rels = unpacked_pptx / "ppt" / "slides" / "_rels" / "slide2.xml.rels"
    assert new_slide.exists()
    assert "../slideLayouts/slideLayout1.xml" in new_rels.read_text(encoding="utf-8")
    assert "/ppt/slides/slide2.xml" in (unpacked_pptx / "[Content_Types].xml").read_text(encoding="utf-8")
    assert 'Target="slides/slide2.xml"' in (unpacked_pptx / "ppt" / "_rels" / "presentation.xml.rels").read_text(
        encoding="utf-8"
    )

    out = capsys.readouterr().out
    assert "Created slide2.xml from slideLayout1.xml" in out
    assert '<p:sldId id="257" r:id="rId3"/>' in out


def test_add_slide_duplicate_strips_notes_rel(unpacked_pptx: Path, capsys: pytest.CaptureFixture[str]):
    slide1_rels = unpacked_pptx / "ppt" / "slides" / "_rels" / "slide1.xml.rels"
    slide1_rels.write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>\n'
        '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>\n'
        "</Relationships>\n",
        encoding="utf-8",
    )

    add_slide.duplicate_slide(unpacked_pptx, "slide1.xml")

    slide2_rels = unpacked_pptx / "ppt" / "slides" / "_rels" / "slide2.xml.rels"
    content = slide2_rels.read_text(encoding="utf-8")
    assert "slideLayout1.xml" in content
    assert "notesSlide" not in content
    assert "Created slide2.xml from slide1.xml" in capsys.readouterr().out


def test_add_slide_cli_and_error_paths(unpacked_pptx: Path, tmp_path: Path):
    ok = run_script("add_slide.py", [str(unpacked_pptx), "slideLayout1.xml"])
    assert ok.returncode == 0
    assert "Created slide2.xml from slideLayout1.xml" in ok.stdout

    bad_args = run_script("add_slide.py", [str(unpacked_pptx)])
    assert bad_args.returncode != 0
    assert "Usage:" in bad_args.stderr

    missing_dir = run_script("add_slide.py", [str(tmp_path / "nope"), "slide1.xml"])
    assert missing_dir.returncode != 0

    missing_layout = run_script("add_slide.py", [str(unpacked_pptx), "slideLayout99.xml"])
    assert missing_layout.returncode != 0

    missing_slide = run_script("add_slide.py", [str(unpacked_pptx), "slide99.xml"])
    assert missing_slide.returncode != 0


# ---------------------------------------------------------------------------
# clean.py
# ---------------------------------------------------------------------------


def test_clean_removes_orphans_and_preserves_referenced(unpacked_pptx: Path):
    # Orphaned slide + its rels + presentation rel + Content_Types override
    (unpacked_pptx / "ppt" / "slides" / "slide99.xml").write_text("<p:sld/>", encoding="utf-8")
    (unpacked_pptx / "ppt" / "slides" / "_rels" / "slide99.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>',
        encoding="utf-8",
    )
    pres_rels = unpacked_pptx / "ppt" / "_rels" / "presentation.xml.rels"
    pres_rels.write_text(
        pres_rels.read_text(encoding="utf-8").replace(
            "</Relationships>",
            '  <Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide99.xml"/>\n</Relationships>',
        ),
        encoding="utf-8",
    )
    ct = unpacked_pptx / "[Content_Types].xml"
    ct.write_text(
        ct.read_text(encoding="utf-8").replace(
            "</Types>",
            '  <Override PartName="/ppt/slides/slide99.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>\n</Types>',
        ),
        encoding="utf-8",
    )

    # [trash] directory
    trash = unpacked_pptx / "[trash]"
    trash.mkdir()
    (trash / "junk.xml").write_text("<junk/>", encoding="utf-8")

    # Unreferenced media, theme, notesSlide, and orphaned chart rels
    media_dir = unpacked_pptx / "ppt" / "media"
    media_dir.mkdir()
    (media_dir / "unused.png").write_bytes(b"png")

    (unpacked_pptx / "ppt" / "theme" / "theme99.xml").write_text("<a:theme/>", encoding="utf-8")

    notes_dir = unpacked_pptx / "ppt" / "notesSlides"
    (notes_dir / "_rels").mkdir(parents=True)
    (notes_dir / "notesSlide99.xml").write_text("<p:notes/>", encoding="utf-8")
    (notes_dir / "_rels" / "notesSlide99.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>',
        encoding="utf-8",
    )

    charts_rels = unpacked_pptx / "ppt" / "charts" / "_rels"
    charts_rels.mkdir(parents=True)
    (charts_rels / "chart1.xml.rels").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>',
        encoding="utf-8",
    )

    removed = clean.clean_unused_files(unpacked_pptx)

    assert "ppt/slides/slide99.xml" in removed
    assert "ppt/slides/_rels/slide99.xml.rels" in removed
    assert "[trash]/junk.xml" in removed
    assert "ppt/media/unused.png" in removed
    assert "ppt/theme/theme99.xml" in removed
    assert "ppt/notesSlides/notesSlide99.xml" in removed
    assert "ppt/charts/_rels/chart1.xml.rels" in removed
    assert not trash.exists()
    assert "slide99.xml" not in pres_rels.read_text(encoding="utf-8")
    assert "slide99.xml" not in ct.read_text(encoding="utf-8")

    # Referenced assets stay intact
    assert (unpacked_pptx / "ppt" / "slides" / "slide1.xml").exists()
    assert (unpacked_pptx / "ppt" / "theme" / "theme1.xml").exists()


def test_clean_cli(unpacked_pptx: Path, tmp_path: Path):
    res = run_script("clean.py", [str(unpacked_pptx)])
    assert res.returncode == 0
    assert "No unreferenced files found" in res.stdout

    missing = run_script("clean.py", [str(tmp_path / "does_not_exist")])
    assert missing.returncode != 0

    bad_args = run_script("clean.py", [])
    assert bad_args.returncode != 0


# ---------------------------------------------------------------------------
# thumbnail.py
# ---------------------------------------------------------------------------


def _load_thumbnail_module(monkeypatch: pytest.MonkeyPatch):
    """Import thumbnail.py, providing a lightweight PIL stub only if Pillow is absent."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        pil_mod = types.ModuleType("PIL")

        class _FakeImage:
            def __init__(self, size: tuple[int, int]):
                self.size = size
                self.width, self.height = size

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def thumbnail(self, max_size: tuple[int, int], *_args, **_kwargs):
                self.size = max_size
                self.width, self.height = max_size

            def paste(self, *_args, **_kwargs):
                pass

            def save(self, path, *_args, **_kwargs):
                Path(path).write_bytes(b"\xff\xd8\xff\xd9")

        class _FakeDraw:
            def line(self, *_args, **_kwargs):
                pass

            def textbbox(self, *_args, **_kwargs):
                return (0, 0, 40, 12)

            def text(self, *_args, **_kwargs):
                pass

            def rectangle(self, *_args, **_kwargs):
                pass

        image_mod = types.ModuleType("PIL.Image")
        image_mod.Image = _FakeImage
        image_mod.Resampling = types.SimpleNamespace(LANCZOS=1)
        image_mod.new = lambda _mode, size, color=None: _FakeImage(size)
        image_mod.open = lambda _path: _FakeImage((640, 360))

        draw_mod = types.ModuleType("PIL.ImageDraw")
        draw_mod.Draw = lambda _img: _FakeDraw()

        font_mod = types.ModuleType("PIL.ImageFont")
        font_mod.load_default = lambda size=None: object()

        pil_mod.Image = image_mod
        pil_mod.ImageDraw = draw_mod
        pil_mod.ImageFont = font_mod

        monkeypatch.setitem(sys.modules, "PIL", pil_mod)
        monkeypatch.setitem(sys.modules, "PIL.Image", image_mod)
        monkeypatch.setitem(sys.modules, "PIL.ImageDraw", draw_mod)
        monkeypatch.setitem(sys.modules, "PIL.ImageFont", font_mod)

    sys.modules.pop("thumbnail", None)
    return importlib.import_module("thumbnail")


def test_thumbnail_get_slide_info_visible_and_hidden(
    unpacked_pptx: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    thumbnail = _load_thumbnail_module(monkeypatch)

    # Add a second hidden slide to presentation.xml and presentation.xml.rels
    pres_xml = unpacked_pptx / "ppt" / "presentation.xml"
    pres_xml.write_text(
        pres_xml.read_text(encoding="utf-8").replace(
            "</p:sldIdLst>",
            '  <p:sldId id="257" r:id="rId3" show="0"/>\n  </p:sldIdLst>',
        ),
        encoding="utf-8",
    )
    pres_rels = unpacked_pptx / "ppt" / "_rels" / "presentation.xml.rels"
    pres_rels.write_text(
        pres_rels.read_text(encoding="utf-8").replace(
            "</Relationships>",
            '  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>\n</Relationships>',
        ),
        encoding="utf-8",
    )
    pptx_file = zip_dir(unpacked_pptx, tmp_path / "hidden.pptx")

    info = thumbnail.get_slide_info(pptx_file)
    assert info == [
        {"name": "slide1.xml", "hidden": False},
        {"name": "slide2.xml", "hidden": True},
    ]


def test_thumbnail_build_slide_list_and_create_grids(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    thumbnail = _load_thumbnail_module(monkeypatch)

    vis1 = tmp_path / "slide-1.jpg"
    vis2 = tmp_path / "slide-2.jpg"
    vis1.write_bytes(b"\xff\xd8\xff\xd9")
    vis2.write_bytes(b"\xff\xd8\xff\xd9")

    slide_info = [
        {"name": "slide1.xml", "hidden": False},
        {"name": "slide2.xml", "hidden": True},
        {"name": "slide3.xml", "hidden": False},
    ]
    slides = thumbnail.build_slide_list(slide_info, [vis1, vis2], tmp_path)
    assert len(slides) == 3
    assert slides[0][1] == "slide1.xml"
    assert slides[1][1] == "slide2.xml (hidden)"
    assert slides[1][0].exists()
    assert slides[2][1] == "slide3.xml"

    # cols=1 -> max_per_grid = 1 * 2 = 2 -> 3 slides split into 2 grid files
    out_prefix = tmp_path / "out" / "grid.jpg"
    grids = thumbnail.create_grids(slides, cols=1, width=200, output_path=out_prefix)
    assert len(grids) == 2
    assert Path(grids[0]).name == "grid-1.jpg"
    assert Path(grids[1]).name == "grid-2.jpg"
    assert all(Path(g).exists() for g in grids)


def test_thumbnail_cli_and_conversion_error_paths(
    packed_pptx: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    thumbnail = _load_thumbnail_module(monkeypatch)

    # Non-existent file
    monkeypatch.setattr(sys, "argv", ["thumbnail.py", str(tmp_path / "missing.pptx")])
    with pytest.raises(SystemExit) as exc:
        thumbnail.main()
    assert exc.value.code == 1
    assert "Invalid PowerPoint file" in capsys.readouterr().err

    # Wrong extension
    not_pptx = tmp_path / "notes.txt"
    not_pptx.write_text("hi", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["thumbnail.py", str(not_pptx)])
    with pytest.raises(SystemExit) as exc:
        thumbnail.main()
    assert exc.value.code == 1

    # convert_to_images raises when soffice fails
    monkeypatch.setattr(
        thumbnail.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 1, "", "soffice error"),
    )
    with pytest.raises(RuntimeError, match="PDF conversion failed"):
        thumbnail.convert_to_images(packed_pptx, tmp_path)

    # --cols > MAX_COLS warns and exits 1 when no slides converted
    monkeypatch.setattr(thumbnail, "convert_to_images", lambda _p, _t: [])
    monkeypatch.setattr(sys, "argv", ["thumbnail.py", str(packed_pptx), str(tmp_path / "g"), "--cols", "9"])
    with pytest.raises(SystemExit) as exc:
        thumbnail.main()
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert f"Warning: Columns limited to {thumbnail.MAX_COLS}" in captured.out
    assert "No slides found" in captured.err
