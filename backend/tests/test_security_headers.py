"""Security headers from the ArgosX report are present on API, health and static responses."""
from fastapi.testclient import TestClient

from app.main import create_app
from app.security import HEADERS

NAMES = {n.decode() for n, _ in HEADERS}


def test_headers_on_api_and_health_and_websocket_still_works():
    with TestClient(create_app("simulation")) as client:
        for path in ("/health", "/api/v1/market", "/does-not-exist"):
            got = {k.lower() for k in client.get(path).headers}
            assert NAMES <= got, (path, NAMES - got)
        assert "frame-ancestors 'none'" in client.get("/health").headers["content-security-policy"]
        assert client.get("/health").headers["x-frame-options"] == "DENY"
        with client.websocket_connect("/ws/market") as socket:
            assert socket.receive_json()["event"] == "book_snapshot"


def test_cors_headers_are_not_overwritten():
    with TestClient(create_app("simulation")) as client:
        r = client.get("/health", headers={"Origin": "http://localhost:5173"})
        assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
