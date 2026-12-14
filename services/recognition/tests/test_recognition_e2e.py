from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import main


def make_synthetic_plan() -> bytes:
    image = Image.new("RGB", (1200, 900), "white")
    draw = ImageDraw.Draw(image)
    dark = (35, 35, 35)

    # A thick rectangular exterior wall ring.
    draw.rectangle((150, 120, 1050, 780), fill=dark)
    draw.rectangle((170, 140, 1030, 760), fill="white")

    # Internal partitions with realistic 18 px line thickness.
    draw.rectangle((580, 140, 598, 760), fill=dark)
    draw.rectangle((170, 440, 580, 458), fill=dark)
    draw.rectangle((598, 500, 1030, 518), fill=dark)

    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_upload_runs_opencv_and_returns_house_spec(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA_ROOT", tmp_path)
    client = TestClient(main.app)

    response = client.post(
        "/api/v1/recognitions",
        data={"total_width_mm": "12000"},
        files={"file": ("synthetic-plan.png", make_synthetic_plan(), "image/png")},
    )

    assert response.status_code == 201, response.text
    result = response.json()
    assert result["status"] == "needs_review"
    assert result["recognition"]["wall_count"] >= 4
    assert result["house_spec"]["units"] == "mm"
    assert result["house_spec"]["walls"]
    assert result["house_spec"]["rooms"] == []
    assert any("人工核对" in warning for warning in result["warnings"])

    overlay_response = client.get(result["artifacts"]["overlay"])
    assert overlay_response.status_code == 200
    assert overlay_response.headers["content-type"].startswith("image/png")

    confirmation = client.post(
        f"/api/v1/recognitions/{result['id']}/confirm",
        json={"house_spec": result["house_spec"]},
    )
    assert confirmation.status_code == 200, confirmation.text
    assert confirmation.json()["status"] == "confirmed"


def test_opt_in_preview_without_known_dimensions(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA_ROOT", tmp_path)
    response = TestClient(main.app).post(
        "/api/v1/recognitions",
        data={"allow_estimated_scale": "true"},
        files={"file": ("synthetic-plan.png", make_synthetic_plan(), "image/png")},
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["status"] == "needs_review"
    assert result["recognition"]["scale_status"] == "estimated_preview"
    assert result["recognition"]["scale_source"] == "nominal_detected_width_12000mm"
    assert any("并非真实测量" in w for w in result["warnings"])
    assert result["house_spec"]["walls"]
    assert result["preview_geometry"]["roof"] == "not_modeled"
    assert len(result["preview_geometry"]["wall_roles"]) == len(result["house_spec"]["walls"])
