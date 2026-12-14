from app.models import HouseSpec
from app.preview import build_preview_geometry


def spec(segments, rooms=()):
    return HouseSpec.model_validate({
        "walls": [{"id": name, "a": a, "b": b, "thickness": 200}
                  for name, a, b in segments], "rooms": list(rooms)
    })


def test_l_shape_not_filled_with_rectangle():
    result = build_preview_geometry(spec([
        ("a", [0, 0], [6000, 0]), ("b", [6000, 0], [6000, 3000]),
        ("c", [6000, 3000], [3000, 3000]), ("d", [3000, 3000], [3000, 6000]),
        ("e", [3000, 6000], [0, 6000]), ("f", [0, 6000], [0, 0]),
    ]))
    assert len(result["regions"]) == 1
    assert len(result["regions"][0]["outline"]) >= 6
    assert 20 < result["regions"][0]["area_m2_estimate"] < 30
    assert all(w["role"] == "exterior" for w in result["wall_roles"])
    assert result["roof"] == "not_modeled"


def test_interior_partition_and_source_label():
    result = build_preview_geometry(spec([
        ("n", [-3000, 0], [3000, 0]), ("e", [3000, 0], [3000, 4000]),
        ("s", [3000, 4000], [-3000, 4000]), ("w", [-3000, 4000], [-3000, 0]),
        ("partition", [0, 0], [0, 4000]),
    ], [{"id": "left", "name": "客房", "at": [-1500, 2000]}]))
    assert len(result["regions"]) == 2
    assert any(r["label"] == "客房" for r in result["regions"])
    assert {r["wall_id"]: r["role"] for r in result["wall_roles"]}["partition"] == "interior"


def test_unclosed_perimeter_has_no_invented_floor():
    result = build_preview_geometry(spec([
        ("a", [0, 0], [6000, 0]), ("b", [6000, 0], [6000, 4000]),
        ("c", [6000, 4000], [0, 4000]),
    ]))
    assert not result["regions"]
    assert result["warnings"]
