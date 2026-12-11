from app.quality import compare_wall_sets


def wall(identifier, a, b, thickness=200):
    return {"id": identifier, "a": a, "b": b, "thickness": thickness}


def test_wall_metrics_match_exact_geometry():
    expected = [
        wall("north", [0, 0], [6000, 0]),
        wall("west", [0, 0], [0, 4000], 240),
    ]
    report = compare_wall_sets(expected, expected)

    assert report["wall_recall"] == 1
    assert report["wall_precision"] == 1
    assert report["wall_f1"] == 1
    assert report["median_centerline_offset_mm"] == 0
    assert report["median_thickness_error_mm"] == 0


def test_wall_metrics_report_offset_and_missing_walls():
    expected = [
        wall("north", [0, 0], [6000, 0], 240),
        wall("south", [0, 4000], [6000, 4000], 240),
    ]
    actual = [wall("north-detected", [0, 30], [6000, 30], 200)]

    report = compare_wall_sets(expected, actual, centerline_tolerance_mm=80)

    assert report["wall_recall"] == 0.5
    assert report["wall_precision"] == 1
    assert report["median_centerline_offset_mm"] == 30
    assert report["median_thickness_error_mm"] == 40
    assert report["unmatched_expected_wall_ids"] == ["south"]


def test_parallel_but_disjoint_wall_is_not_a_match():
    expected = [wall("expected", [0, 0], [1000, 0])]
    actual = [wall("actual", [2000, 0], [3000, 0])]

    report = compare_wall_sets(expected, actual)

    assert report["wall_recall"] == 0
    assert report["wall_precision"] == 0
    assert report["unmatched_expected_wall_ids"] == ["expected"]
    assert report["unmatched_actual_wall_ids"] == ["actual"]
