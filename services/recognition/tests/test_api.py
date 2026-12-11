from fastapi.testclient import TestClient

from app import main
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



def test_dxf_upload_does_not_require_pixel_scale(tmp_path, monkeypatch):
    from app.models import HouseSpec

    monkeypatch.setattr(main, "DATA_ROOT", tmp_path)

    def fake_cad_recognition(drawing_path, output_dir, project_name, *args):
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "analysis.png").write_bytes(b"cad-preview")
        spec = HouseSpec.model_validate(
            {
                "version": 1,
                "name": project_name,
                "units": "mm",
                "height": 3000,
                "walls": [
                    {
                        "id": "wall-1",
                        "a": [0, 0],
                        "b": [6000, 0],
                        "thickness": 240,
                    }
                ],
                "rooms": [],
            }
        )
        return spec, {"source_kind": "dxf", "wall_count": 1}, ["需要人工复核"]

    monkeypatch.setattr(main, "run_cad_recognition", fake_cad_recognition)
    client = TestClient(main.app)
    response = client.post(
        "/api/v1/recognitions",
        files={"file": ("plan.dxf", b"mock-dxf-content", "application/dxf")},
    )

    assert response.status_code == 201, response.text
    result = response.json()
    assert result["source"]["input_kind"] == "dxf"
    assert result["recognition"]["wall_count"] == 1
    assert "overlay" in result["artifacts"]


def test_request_body_limit_rejects_before_route_parsing():
    from fastapi import FastAPI, Request
    from app.main import RequestBodyLimitMiddleware

    limited_app = FastAPI()

    @limited_app.post("/upload")
    async def receive_upload(request: Request):
        body = await request.body()
        return {"length": len(body)}

    limited_app.add_middleware(RequestBodyLimitMiddleware, max_bytes=32)
    limited_client = TestClient(limited_app)
    response = limited_client.post("/upload", content=b"x" * 33)

    assert response.status_code == 413


def test_pdf_page_pixel_limit_is_checked_before_render(monkeypatch):
    import fitz
    import pytest
    from fastapi import HTTPException
    from app import main

    document = fitz.open()
    document.new_page(width=1000, height=1000)
    payload = document.tobytes()
    document.close()
    monkeypatch.setattr(main, "MAX_IMAGE_PIXELS", 10000)

    with pytest.raises(HTTPException) as error:
        main._pdf_page_count(payload, 0)

    assert error.value.status_code == 413
