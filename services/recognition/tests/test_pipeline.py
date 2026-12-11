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


def test_cad_opening_types_and_wall_metadata_are_normalized():
    draft = {
        "height": 3000,
        "walls": [
            {
                "a": [0, 0],
                "b": [6000, 0],
                "t": 240,
                "bearing": True,
                "status": "new",
                "flush": "N",
                "openings": [
                    {"type": "sliding", "from": 1800, "to": 3000, "head": 2400}
                ],
            }
        ],
        "rooms": [{"at": [3000, 2000], "name": "客厅", "area": 18.5}],
    }
    spec = build_house_spec(draft, {"bearing_by": "cad"}, "CAD 户型")

    wall = spec.walls[0]
    assert wall.status == "new"
    assert wall.flush == "N"
    assert wall.bearing_status == "thickness_guess"
    assert wall.openings[0].type == "door"
    assert wall.openings[0].start_mm == 1800
    assert spec.rooms[0].name == "客厅"
    assert spec.rooms[0].area == 18.5


def test_diagonal_wall_opening_uses_distance_from_wall_start():
    draft = {
        "height": 3000,
        "walls": [
            {
                "a": [0, 0],
                "b": [3000, 4000],
                "t": 120,
                "openings": [{"type": "window", "from": 500, "to": 1500}],
            }
        ],
        "rooms": [],
    }
    spec = build_house_spec(draft, {"bearing_by": "unknown"}, "斜墙户型")
    opening = spec.walls[0].openings[0]

    assert opening.start_mm == 500
    assert opening.end_mm == 1500
