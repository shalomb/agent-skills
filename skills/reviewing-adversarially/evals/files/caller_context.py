"""Untouched caller in the repo that invokes parse_timeout()."""

from config import parse_timeout


def build_client_options(env: dict[str, str]) -> dict[str, int]:
    """Convert configured timeout in seconds to milliseconds for the SDK."""
    timeout_sec = parse_timeout(env.get("HTTP_TIMEOUT", ""))
    return {"timeout_ms": timeout_sec * 1000}
