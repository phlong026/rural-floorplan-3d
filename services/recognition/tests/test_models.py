import pytest
from pydantic import ValidationError

from app.models import HouseSpec


def valid_spec():
    return {
        "version": 1,
        "name": "测试户型",
        "units": "mm",
        "height": 3000,
        "walls": [
            {
                "id": "wall-1",
                "a": [0, 0],
                "b": [6000, 0],
                "thickness": 240,
                "openings": [
                    {
                        "id": "window-1",
                        "type": "window",
                        "from": 1000,
                        "to": 2200,
                        "sill": 900,
                        "head": 2400,
                    }
                ],
            }
        ],
        "rooms": [],
    }


def test_house_spec_accepts_valid_opening():
    spec = HouseSpec.model_validate(valid_spec())
    assert spec.walls[0].openings[0].start_mm == 1000
    assert spec.model_dump(by_alias=True)["walls"][0]["openings"][0]["from"] == 1000


def test_house_spec_rejects_opening_beyond_wall():
    payload = valid_spec()
    payload["walls"][0]["openings"][0]["to"] = 7000
    with pytest.raises(ValidationError):
        HouseSpec.model_validate(payload)


def test_house_spec_rejects_overlapping_openings():
    payload = valid_spec()
    payload["walls"][0]["openings"].append(
        {"type": "door", "from": 1800, "to": 2600, "head": 2100}
    )
    with pytest.raises(ValidationError):
        HouseSpec.model_validate(payload)


def test_house_spec_rejects_opening_above_floor_height():
    payload = valid_spec()
    payload["walls"][0]["openings"][0]["head"] = 3200
    with pytest.raises(ValidationError):
        HouseSpec.model_validate(payload)


def test_house_spec_rejects_reversed_opening_interval():
    payload = valid_spec()
    payload["walls"][0]["openings"][0]["from"] = 3000
    payload["walls"][0]["openings"][0]["to"] = 1000
    with pytest.raises(ValidationError):
        HouseSpec.model_validate(payload)
