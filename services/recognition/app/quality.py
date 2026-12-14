from __future__ import annotations

import math
from statistics import median
from typing import Any


def _segment(wall: dict[str, Any]) -> tuple[tuple[float, float], tuple[float, float], float]:
    a = tuple(float(value) for value in wall["a"])
    b = tuple(float(value) for value in wall["b"])
    return a, b, math.dist(a, b)


def _angle_difference(a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = a
    bx, by = b
    angle_a = math.atan2(ay, ax)
    angle_b = math.atan2(by, bx)
    difference = abs((angle_a - angle_b + math.pi / 2) % math.pi - math.pi / 2)
    return math.degrees(difference)


def _overlap_and_offset(
    expected: dict[str, Any],
    actual: dict[str, Any],
    angle_tolerance_deg: float,
    centerline_tolerance_mm: float,
) -> tuple[float, float] | None:
    ea, eb, expected_length = _segment(expected)
    aa, ab, actual_length = _segment(actual)
    if expected_length <= 0 or actual_length <= 0:
        return None

    ev = (eb[0] - ea[0], eb[1] - ea[1])
    av = (ab[0] - aa[0], ab[1] - aa[1])
    if _angle_difference(ev, av) > angle_tolerance_deg:
        return None

    ux, uy = ev[0] / expected_length, ev[1] / expected_length
    perpendicular_offset = abs((aa[0] - ea[0]) * -uy + (aa[1] - ea[1]) * ux)
    if perpendicular_offset > centerline_tolerance_mm:
        return None

    expected_projection = sorted((0.0, expected_length))
    actual_start = (aa[0] - ea[0]) * ux + (aa[1] - ea[1]) * uy
    actual_end = (ab[0] - ea[0]) * ux + (ab[1] - ea[1]) * uy
    actual_projection = sorted((actual_start, actual_end))
    overlap = max(
        0.0,
        min(expected_projection[1], actual_projection[1])
        - max(expected_projection[0], actual_projection[0]),
    )
    if overlap <= 0:
        return None
    return overlap, perpendicular_offset


def compare_wall_sets(
    expected_walls: list[dict[str, Any]],
    actual_walls: list[dict[str, Any]],
    *,
    centerline_tolerance_mm: float = 80.0,
    angle_tolerance_deg: float = 5.0,
) -> dict[str, Any]:
    """Compare extracted wall centerlines against a reviewed ground-truth HouseSpec.

    This is a regression metric, not a structural-safety or construction-acceptance test.
    """
    expected_total = sum(_segment(wall)[2] for wall in expected_walls)
    actual_total = sum(_segment(wall)[2] for wall in actual_walls)
    candidates: list[tuple[float, int, int, float]] = []

    for expected_index, expected in enumerate(expected_walls):
        for actual_index, actual in enumerate(actual_walls):
            result = _overlap_and_offset(
                expected, actual, angle_tolerance_deg, centerline_tolerance_mm
            )
            if result is not None:
                overlap, offset = result
                candidates.append((overlap, expected_index, actual_index, offset))

    # Greedy one-to-one matching prevents a single predicted segment from inflating recall.
    candidates.sort(reverse=True)
    used_expected: set[int] = set()
    used_actual: set[int] = set()
    matched_expected_length = 0.0
    matched_actual_length = 0.0
    offsets: list[float] = []
    thickness_errors: list[float] = []

    for overlap, expected_index, actual_index, offset in candidates:
        if expected_index in used_expected or actual_index in used_actual:
            continue
        used_expected.add(expected_index)
        used_actual.add(actual_index)
        matched_expected_length += overlap
        matched_actual_length += overlap
        offsets.append(offset)
        expected_t = float(expected_walls[expected_index].get("thickness", 0))
        actual_t = float(actual_walls[actual_index].get("thickness", 0))
        if expected_t > 0 and actual_t > 0:
            thickness_errors.append(abs(expected_t - actual_t))

    recall = matched_expected_length / expected_total if expected_total else 0.0
    precision = matched_actual_length / actual_total if actual_total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    return {
        "expected_wall_count": len(expected_walls),
        "actual_wall_count": len(actual_walls),
        "expected_total_length_mm": round(expected_total, 2),
        "actual_total_length_mm": round(actual_total, 2),
        "matched_length_mm": round(matched_expected_length, 2),
        "wall_recall": round(recall, 4),
        "wall_precision": round(precision, 4),
        "wall_f1": round(f1, 4),
        "median_centerline_offset_mm": round(median(offsets), 2) if offsets else None,
        "median_thickness_error_mm": round(median(thickness_errors), 2) if thickness_errors else None,
        "unmatched_expected_wall_ids": [
            str(wall.get("id", index))
            for index, wall in enumerate(expected_walls)
            if index not in used_expected
        ],
        "unmatched_actual_wall_ids": [
            str(wall.get("id", index))
            for index, wall in enumerate(actual_walls)
            if index not in used_actual
        ],
        "tolerances": {
            "centerline_mm": centerline_tolerance_mm,
            "angle_degrees": angle_tolerance_deg,
        },
        "note": "仅用于识别回归对比；不构成结构安全或施工验收结论。",
    }
