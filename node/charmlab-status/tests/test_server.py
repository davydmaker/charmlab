import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from charmlab_status.server import make_handler


@pytest.fixture
def url():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(lambda: {"led": {"color": "green", "mode": "solid"}, "texto": "ação"}, "secret-token"))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def get(url, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {})) as r:
            return r.status, r.read().decode(), r.headers.get("Content-Type")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers.get("Content-Type")


def test_status(url):
    code, body, kind = get(url + "/status")
    assert code == 200 and kind.startswith("application/json") and '"ação"' in body


def test_health_token(url):
    assert get(url + "/health", {"X-Charmlab-Token": "secret-token"})[:2] == (200, "ok")
    assert get(url + "/health", {"X-Charmlab-Token": "wrong"})[:2] == (404, "")
    assert get(url + "/health")[:2] == (404, "")


def test_other_paths(url):
    assert get(url + "/")[0] == 404
    assert get(url + "/status/x")[0] == 404


def test_checks_that_stopped_are_not_reported_as_good():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(lambda: {}, "secret-token", lambda: False))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    assert get(url + "/status")[0] == 503
    assert get(url + "/health", {"X-Charmlab-Token": "secret-token"})[0] == 503
    assert get(url + "/health")[0] == 404
    httpd.shutdown()
