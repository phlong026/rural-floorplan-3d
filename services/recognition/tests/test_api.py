from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_upload_requires_scale_information():
    response = client.post(
        "/api/v1/recognitions",
        files={"file": ("plan.png", b"not-an-image", "image/png")},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "scale_required"
