"""Offline unit tests for src/parser.py."""

from src.models import ImageMetadata, TeamsMessage
from src.parser import TeamsParser


class TestCleanText:
    def test_empty_or_none_returns_empty_string(self):
        assert TeamsParser.clean_text("") == ""
        assert TeamsParser.clean_text(None) == ""  # type: ignore[arg-type]

    def test_strips_pua_icons_control_chars_and_combining_marks(self):
        # \ue001 (PUA icon), \x07 (control), \u200b (format/Cf), e + \u0301 (combining acute)
        dirty = "  \ue001Hello\u200b \x07Worlde\u0301\nLine 2\uf8ff  "
        assert TeamsParser.clean_text(dirty) == "Hello Worlde\nLine 2"

    def test_preserves_normal_whitespace_and_punctuation(self):
        text = "  Line one\n\tLine two: 100% ready!  "
        assert TeamsParser.clean_text(text) == "Line one\n\tLine two: 100% ready!"


class TestHtmlToMarkdown:
    def test_converts_formatting_links_and_lists(self):
        html = (
            "<p>Hello <strong>Team</strong>, check "
            '<a href="https://docs.example.com/guide">the guide</a>:</p>'
            "<ul><li>Item one</li><li>Item two</li></ul>"
        )
        md = TeamsParser.html_to_markdown(html)
        assert "**Team**" in md
        assert "[the guide](https://docs.example.com/guide)" in md
        assert "* Item one" in md
        assert "* Item two" in md

    def test_does_not_hard_wrap_long_lines(self):
        long_text = "word " * 40
        md = TeamsParser.html_to_markdown(f"<p>{long_text}</p>")
        assert "\n" not in md


class TestExtractImages:
    def test_extracts_http_images_and_skips_data_uris_and_missing_src(self):
        html = """
        <div>
            <img src="https://cdn.example.com/diagram.png" alt="System diagram" />
            <img src="data:image/png;base64,iVBORw0KGgo=" alt="Inline pixel" />
            <img alt="No source" />
            <img src="https://cdn.example.com/photo.jpg" />
        </div>
        """
        images = TeamsParser.extract_images(html)
        assert images == [
            ImageMetadata(
                alt="System diagram",
                src="https://cdn.example.com/diagram.png",
            ),
            ImageMetadata(
                alt=None,
                src="https://cdn.example.com/photo.jpg",
            ),
        ]

    def test_returns_empty_list_when_no_images(self):
        assert TeamsParser.extract_images("<p>Plain text</p>") == []


class TestParseMessage:
    def test_parses_rich_message_block(self):
        html = (
            '<div data-tid="message-body">'
            "<p>Deploy complete: see "
            '<a href="https://status.example.com/run/42">run 42</a>.</p>'
            '<img src="https://cdn.example.com/chart.png" alt="Latency chart" />'
            "</div>"
        )
        msg = TeamsParser.parse_message(
            body_html=html,
            author=" \ue010Jane Example\u200b ",
            timestamp=" 2026-01-15T14:00:00Z\u200b ",
        )
        assert isinstance(msg, TeamsMessage)
        assert msg.author == "Jane Example"
        assert msg.timestamp == "2026-01-15T14:00:00Z"
        assert "[run 42](https://status.example.com/run/42)" in msg.body
        assert msg.images == [
            ImageMetadata(
                alt="Latency chart",
                src="https://cdn.example.com/chart.png",
            )
        ]

    def test_defaults_author_and_timestamp(self):
        msg = TeamsParser.parse_message("<p>Quick update</p>")
        assert msg.author == "Unknown"
        assert msg.timestamp is None
        assert msg.body == "Quick update"
        assert msg.images == []
