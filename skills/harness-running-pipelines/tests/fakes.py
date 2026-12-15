"""Fake HTTP objects shared by the script tests."""


class FakeResponse:
    def __init__(self, payload=None, status=200, text=""):
        self._payload = payload
        self.status_code = status
        self.ok = status < 400
        self.text = text

    def json(self):
        return self._payload


class FakeHttp:
    """Maps (method, url-substring) to responses and records every call."""

    def __init__(self):
        self.routes = []
        self.calls = []

    def add(self, method, fragment, response):
        self.routes.append((method, fragment, response))

    def _handle(self, method, url, **kw):
        self.calls.append({"method": method, "url": url, **kw})
        for m, frag, resp in self.routes:
            if m == method and frag in url:
                return resp
        raise AssertionError(f"unexpected {method} {url}")

    def get(self, url, **kw):
        return self._handle("GET", url, **kw)

    def post(self, url, **kw):
        return self._handle("POST", url, **kw)

    def put(self, url, **kw):
        return self._handle("PUT", url, **kw)

    def delete(self, url, **kw):
        return self._handle("DELETE", url, **kw)
