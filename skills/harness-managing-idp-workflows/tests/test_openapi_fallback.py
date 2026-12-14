"""Tests for scripts/openapi_fallback.py and scripts/openapi_discovery.py."""

import sys
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

FIXTURE_SPEC = {
    "openapi": "3.0.0",
    "info": {"title": "Harness", "version": "test"},
    "paths": {
        "/pipeline/api/pipeline/execute/{identifier}": {
            "post": {"summary": "Execute a pipeline", "parameters": []}
        }
    },
}


@pytest.fixture
def resolver(monkeypatch):
    import openapi_discovery
    import openapi_fallback

    monkeypatch.setattr(openapi_fallback, "load_spec", lambda refresh=False: FIXTURE_SPEC)
    return openapi_fallback.OpenAPIResolver()


def test_fallback_imports_the_discovery_module():
    import openapi_fallback

    assert openapi_fallback.load_spec is not None


def test_discovery_cache_lives_at_the_skill_root():
    import openapi_discovery

    assert openapi_discovery.CACHE_DIR == SKILL_DIR / "openapi-cache"


def test_resolver_documents_a_known_endpoint(resolver):
    docs = resolver.resolve_endpoint("/pipeline/api/pipeline/execute/{identifier}", "POST")
    assert "Execute a pipeline" in docs


def test_resolver_searches_endpoints(resolver):
    assert resolver.search("execute")[0][0] == "/pipeline/api/pipeline/execute/{identifier}"
