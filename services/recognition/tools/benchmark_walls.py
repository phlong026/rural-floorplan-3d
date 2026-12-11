from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.quality import compare_wall_sets


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare recognized wall centerlines with a reviewed HouseSpec ground truth."
    )
    parser.add_argument("expected", type=Path, help="Reviewed HouseSpec JSON")
    parser.add_argument("actual", type=Path, help="Recognized HouseSpec JSON")
    parser.add_argument("--centerline-tolerance-mm", type=float, default=80.0)
    parser.add_argument("--angle-tolerance-deg", type=float, default=5.0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    expected = json.loads(args.expected.read_text(encoding="utf-8"))
    actual = json.loads(args.actual.read_text(encoding="utf-8"))
    report = compare_wall_sets(
        expected.get("walls", []),
        actual.get("walls", []),
        centerline_tolerance_mm=args.centerline_tolerance_mm,
        angle_tolerance_deg=args.angle_tolerance_deg,
    )
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
