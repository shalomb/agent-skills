"""Offline unit tests for src/models.py."""

import pytest
from pydantic import ValidationError

from src.models import ImageMetadata, TeamsMessage


class TestImageMetadata:
    def test_defaults_are_none(self):
        img = ImageMetadata()
        assert img.alt is None
        assert img.src is None
        assert img.local_path is None

    def test_full_fields_and_roundtrip(self):
        img = ImageMetadata(
            alt="Architecture diagram",
            src="https://cdn.example.com/images/arch.png",
            local_path="/tmp/arch.png",
        )
        dumped = img.model_dump()
        assert dumped == {
            "alt": "Architecture diagram",
            "src": "https://cdn.example.com/images/arch.png",
            "local_path": "/tmp/arch.png",
        }
        restored = ImageMetadata.model_validate_json(img.model_dump_json())
        assert restored == img


class TestTeamsMessage:
    def test_minimal_message_defaults(self):
        msg = TeamsMessage(author="Alice Example", body="Hello team")
        assert msg.author == "Alice Example"
        assert msg.body == "Hello team"
        assert msg.timestamp is None
        assert msg.images == []

    def test_images_default_list_is_not_shared(self):
        m1 = TeamsMessage(author="Alice", body="First")
        m2 = TeamsMessage(author="Bob", body="Second")
        m1.images.append(ImageMetadata(src="https://cdn.example.com/a.png"))
        assert m2.images == []

    def test_nested_images_and_json_roundtrip(self):
        msg = TeamsMessage(
            author="Alice Example",
            body="See attached screenshot",
            timestamp="2026-01-15T10:30:00Z",
            images=[
                ImageMetadata(
                    alt="Screenshot",
                    src="https://cdn.example.com/shot.png",
                )
            ],
        )
        raw = msg.model_dump_json()
        restored = TeamsMessage.model_validate_json(raw)
        assert restored == msg
        assert restored.images[0].alt == "Screenshot"
        assert restored.images[0].local_path is None

    def test_missing_required_fields_raises(self):
        with pytest.raises(ValidationError):
            TeamsMessage(author="Alice")  # type: ignore[call-arg]
        with pytest.raises(ValidationError):
            TeamsMessage(body="No author")  # type: ignore[call-arg]
