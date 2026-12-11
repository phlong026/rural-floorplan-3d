from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class OpeningSpec(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", allow_inf_nan=False)

    id: str | None = None
    type: Literal["door", "window", "hole"]
    start_mm: float = Field(alias="from", ge=0)
    end_mm: float = Field(alias="to", gt=0)
    sill: float = Field(default=0, ge=0)
    head: float = Field(default=2100, gt=0)
    confidence: Literal["heuristic", "reviewed", "unknown"] | None = None

    @model_validator(mode="after")
    def validate_vertical_range(self) -> "OpeningSpec":
        if self.end_mm <= self.start_mm:
            raise ValueError("opening end must be greater than opening start")
        if self.head <= self.sill:
            raise ValueError("opening head must be higher than sill")
        return self


class WallSpec(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", allow_inf_nan=False)

    id: str
    a: tuple[float, float]
    b: tuple[float, float]
    thickness: float = Field(gt=0, le=1500)
    height: float | None = Field(default=None, gt=0, le=15000)
    bearing: bool | None = None
    bearing_status: Literal[
        "color_heuristic", "thickness_guess", "unknown", "reviewed"
    ] | None = None
    bearing_from: Literal["drawing", "inferred", "unknown"] | None = Field(
        default=None, alias="bearingFrom"
    )
    status: Literal["new", "existing"] | None = None
    flush: Literal["N", "S", "E", "W", "C"] | None = None
    openings: list[OpeningSpec] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_geometry(self) -> "WallSpec":
        length = math.dist(self.a, self.b)
        if length < 50:
            raise ValueError("wall length must be at least 50 mm")
        previous_end = -1.0
        for opening in sorted(self.openings, key=lambda item: item.start_mm):
            if opening.end_mm > length + 1:
                raise ValueError(f"opening on wall {self.id} extends beyond the wall")
            if opening.start_mm < previous_end - 1:
                raise ValueError(f"openings on wall {self.id} overlap")
            if self.height is not None and opening.head > self.height + 1:
                raise ValueError(f"opening on wall {self.id} exceeds wall height")
            previous_end = opening.end_mm
        return self


class RoomSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    id: str
    name: str = Field(min_length=1, max_length=80)
    at: tuple[float, float]
    area: float | None = Field(default=None, gt=0, le=10000)


class HouseSpec(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", allow_inf_nan=False)

    version: Literal[1] = 1
    name: str = Field(default="未命名户型", min_length=1, max_length=120)
    units: Literal["mm"] = "mm"
    height: float = Field(default=2800, gt=0, le=15000)
    walls: list[WallSpec] = Field(default_factory=list, min_length=1, max_length=2000)
    rooms: list[RoomSpec] = Field(default_factory=list, max_length=300)

    @model_validator(mode="after")
    def validate_wall_opening_heights(self) -> "HouseSpec":
        for wall in self.walls:
            effective_height = wall.height or self.height
            for opening in wall.openings:
                if opening.head > effective_height + 1:
                    raise ValueError(
                        f"opening on wall {wall.id} exceeds effective wall height"
                    )
        return self


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    house_spec: HouseSpec
