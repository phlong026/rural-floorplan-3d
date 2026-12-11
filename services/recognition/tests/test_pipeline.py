from app.pipeline import build_house_spec


def test_upstream_absolute_opening_coordinates_are_converted_to_local_mm():
    draft = {
        "name": "demo",
        "height": 2800,
        "walls": [
            {
                "id": "W0",
                "a": [1000, 2000],
                "b": [5000, 2000],
                "t": 240,
                "bearing": True,
                "openings": [{"type": "window", "from": 2200, "to": 3400}],
            }
        ],
        "rooms": [],
    }
    analysis = {"bearing_by": "thickness", "segments_px": [{"sure": False}]}

    spec = build_house_spec(draft, analysis, "demo")
    opening = spec.walls[0].openings[0]

    assert opening.start_mm == 1200
    assert opening.end_mm == 2400
    assert opening.sill == 900
    assert opening.head == 2400
    assert spec.walls[0].bearing_status == "thickness_guess"


def test_reversed_vertical_wall_opening_coordinates_are_converted():
    draft = {
        "height": 2800,
        "walls": [
            {
                "id": "W0",
                "a": [4000, 5000],
                "b": [4000, 1000],
                "t": 120,
                "bearing": False,
                "openings": [{"type": "door", "from": 1800, "to": 2800}],
            }
        ],
        "rooms": [],
    }
    spec = build_house_spec(draft, {"bearing_by": "color", "segments_px": [{}]}, "demo")
    opening = spec.walls[0].openings[0]

    assert opening.start_mm == 2200
    assert opening.end_mm == 3200
