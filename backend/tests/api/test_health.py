from fastapi.testclient import TestClient

from app.main import create_app




def test_health_is_ok():
    response = TestClient(create_app()).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_cors_allows_only_the_frontend(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3000")
    client = TestClient(create_app())
    preflight = {"Access-Control-Request-Method": "GET"}

    allowed = client.options("/api/v1/health", headers={**preflight, "Origin": "http://localhost:3000"})
    blocked = client.options("/api/v1/health", headers={**preflight, "Origin": "https://evil.example"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in blocked.headers


def test_docs_are_hidden_in_production(monkeypatch):
    # Production needs real auth, which doesn't exist yet; this test only checks the docs setting.
    monkeypatch.setattr("app.main.check_auth_config", lambda settings: None)
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert TestClient(create_app()).get("/docs").status_code == 404