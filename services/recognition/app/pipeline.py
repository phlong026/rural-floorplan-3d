from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .models import HouseSpec


VENDOR_SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "vendor"
    / "house_plan_designer"
    / "scripts"
)
ANALYZER = VENDOR_SCRIPTS / "analyze.py"


class RecognitionPipelineError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _opening_defaults(kind: str) -> tuple[float, float]:
    if kind == "window":
        return 900.0, 2400.0
    if kind == "hole":
        return 0.0, 2100.0
    return 0.0, 2100.0


def build_house_spec(
    draft: dict[str, Any],
    analysis: dict[str, Any],
    project_name: str,
) -> HouseSpec:
    """Adapt upstream absolute X/Y opening coordinates to local wall distances."""
    default_height = float(draft.get("height") or 2800)
    bearing_method = analysis.get("bearing_by", "unknown")
    walls: list[dict[str, Any]] = []

    for wall in draft.get("walls") or []:
        a = tuple(float(v) for v in wall["a"])
        b = tuple(float(v) for v in wall["b"])
        dx, dy = b[0] - a[0], b[1] - a[1]
        axis = 0 if abs(dx) >= abs(dy) else 1
        axis_start = a[axis]
        axis_end = b[axis]
        length = math.dist(a, b)
        openings: list[dict[str, Any]] = []

        for index, raw in enumerate(wall.get("openings") or []):
            kind = raw.get("type", "hole")
            raw_from = float(raw.get("from", 0))
            raw_to = float(raw.get("to", 0))
            if axis_end >= axis_start:
                local_from = raw_from - axis_start
                local_to = raw_to - axis_start
            else:
                local_from = axis_start - raw_to
                local_to = axis_start - raw_from

            local_from = max(0.0, min(length, local_from))
            local_to = max(0.0, min(length, local_to))
            if local_to - local_from < 1:
                continue

            default_sill, default_head = _opening_defaults(kind)
            openings.append(
                {
                    "id": raw.get("_gap") or f"{wall.get('id', 'wall')}-opening-{index + 1}",
                    "type": kind if kind in {"door", "window", "hole"} else "hole",
                    "from": round(local_from, 2),
                    "to": round(local_to, 2),
                    "sill": float(raw.get("sill", default_sill)),
                    "head": float(raw.get("head", default_head)),
                    "confidence": "heuristic",
                }
            )

        bearing_status = (
            "color_heuristic"
            if bearing_method == "color"
            else "thickness_guess"
            if bearing_method == "thickness"
            else "unknown"
        )
        walls.append(
            {
                "id": str(wall.get("id") or f"wall-{len(walls) + 1}"),
                "a": a,
                "b": b,
                "thickness": float(wall.get("t") or 120),
                "height": default_height,
                "bearing": bool(wall.get("bearing", False)),
                "bearing_status": bearing_status,
                "openings": openings,
            }
        )

    rooms: list[dict[str, Any]] = []
    for index, room in enumerate(draft.get("rooms") or []):
        rooms.append(
            {
                "id": str(room.get("id") or f"room-{index + 1}"),
                "name": str(room.get("name") or f"空间 {index + 1}"),
                "at": tuple(float(v) for v in room["at"]),
                "area": room.get("area"),
            }
        )

    return HouseSpec.model_validate(
        {
            "version": 1,
            "name": project_name or draft.get("name") or "未命名户型",
            "units": "mm",
            "height": default_height,
            "walls": walls,
            "rooms": rooms,
        }
    )


def _read_last_json_line(stdout: str) -> dict[str, Any]:
    for line in reversed([part.strip() for part in stdout.splitlines() if part.strip()]):
        try:
            value = json.loads(line)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    raise RecognitionPipelineError(
        "invalid_analyzer_output", "识别程序没有返回有效的 JSON 结果"
    )


def run_recognition(
    image_path: Path,
    output_dir: Path,
    project_name: str,
    total_width_mm: float | None = None,
    total_height_mm: float | None = None,
    scale_mm_per_px: float | None = None,
) -> tuple[HouseSpec, dict[str, Any], list[str]]:
    if not any(
        value is not None
        for value in (total_width_mm, total_height_mm, scale_mm_per_px)
    ):
        raise RecognitionPipelineError(
            "scale_required",
            "当前版本需要图纸总宽、总深或已知 mm/像素比例中的至少一项；无尺寸自动 OCR 正在后续开发。",
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(ANALYZER),
        str(image_path.resolve()),
        "--out",
        str(output_dir.resolve()),
    ]
    if scale_mm_per_px is not None:
        command.extend(["--scale", str(scale_mm_per_px)])
    if total_width_mm is not None:
        command.extend(["--total-width", str(total_width_mm)])
    if total_height_mm is not None:
        command.extend(["--total-height", str(total_height_mm)])

    try:
        completed = subprocess.run(
            command,
            cwd=str(VENDOR_SCRIPTS),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RecognitionPipelineError(
            "recognition_timeout", "户型识别超过 60 秒，请检查图纸尺寸或降低图片分辨率。"
        ) from exc
    except OSError as exc:
        raise RecognitionPipelineError(
            "recognition_unavailable", f"无法启动户型识别程序：{exc}"
        ) from exc

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "未知识别错误").strip()
        raise RecognitionPipelineError("wall_detection_failed", detail[-1800:])

    _read_last_json_line(completed.stdout)
    try:
        draft = json.loads((output_dir / "draft.json").read_text(encoding="utf-8"))
        analysis = json.loads(
            (output_dir / "analysis.json").read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise RecognitionPipelineError(
            "missing_analysis_artifacts", "识别程序未生成完整的户型分析文件"
        ) from exc

    if not draft.get("walls"):
        raise RecognitionPipelineError(
            "no_walls_detected", "没有识别到可用墙体，请上传更清晰的户型图。"
        )
    try:
        house_spec = build_house_spec(draft, analysis, project_name)
    except ValidationError as exc:
        raise RecognitionPipelineError(
            "invalid_geometry", f"识别结果未通过几何校验：{exc.errors()[:5]}"
        ) from exc
    warnings = [
        "当前输出是户型结构初稿，必须经过人工核对后才能用于正式设计或施工。",
        "当前版本尚未自动识别房间文字，房间名称和房间边界需要后续补充。",
        "门窗类型由墙体断口规则推断，门窗位置和类型需要人工确认。",
    ]
    if analysis.get("bearing_by") == "thickness":
        warnings.append(
            "承重墙仅按墙厚进行了初步推测，不能作为结构安全判断，请依据原始结构图核实。"
        )
    scale_check = analysis.get("scale_check") or {}
    width_scale = scale_check.get("width_scale")
    height_scale = scale_check.get("height_scale")
    if width_scale and height_scale:
        mean_scale = (float(width_scale) + float(height_scale)) / 2
        if mean_scale and abs(float(width_scale) - float(height_scale)) / mean_scale > 0.02:
            warnings.append(
                "图纸总宽与总深换算出的比例相差超过 2%，请检查外轮廓范围或尺寸标注。"
            )
    summary = {
        "wall_count": len(house_spec.walls),
        "opening_count": sum(len(wall.openings) for wall in house_spec.walls),
        "room_count": len(house_spec.rooms),
        "bearing_method": analysis.get("bearing_by", "unknown"),
        "bearing_review_required": True,
        "scale_mm_per_px": round(float(analysis.get("mmPerPx", 0)), 4),
        "scale_source": analysis.get("scale_from", "unknown"),
        "drawing_size_px": analysis.get("size"),
        "estimated_plan_size_mm": analysis.get("outline_mm"),
        "dimension_lines_detected": sum(
            len(lines) for lines in (analysis.get("dims_px") or {}).values()
        ),
        "review_required": True,
    }
    return house_spec, summary, warnings
