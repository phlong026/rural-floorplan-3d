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
CADVEC = VENDOR_SCRIPTS / "cadvec.py"


class RecognitionPipelineError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


DOOR_TYPES = {"door", "double", "unequal", "sliding", "folding", "pocket", "garage"}
WINDOW_TYPES = {"window", "slideWindow", "floorWindow", "highWindow", "bay", "glassWall"}


def _normalize_opening_type(kind: str) -> str:
    if kind in DOOR_TYPES:
        return "door"
    if kind in WINDOW_TYPES:
        return "window"
    return "hole"


def _opening_defaults(kind: str) -> tuple[float, float]:
    if _normalize_opening_type(kind) == "window":
        return 900.0, 2400.0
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
        length = math.dist(a, b)
        axis_aligned = abs(dx) < 1 or abs(dy) < 1
        axis = 0 if abs(dx) >= abs(dy) else 1
        axis_start = a[axis]
        axis_end = b[axis]
        openings: list[dict[str, Any]] = []

        for index, raw in enumerate(wall.get("openings") or []):
            kind = raw.get("type", "hole")
            raw_from = float(raw.get("from", 0))
            raw_to = float(raw.get("to", 0))
            if not axis_aligned:
                local_from, local_to = raw_from, raw_to
            elif axis_end >= axis_start:
                local_from = raw_from - axis_start
                local_to = raw_to - axis_start
            else:
                local_from = axis_start - raw_to
                local_to = axis_start - raw_from

            local_from = max(0.0, min(length, local_from))
            local_to = max(0.0, min(length, local_to))
            if local_to - local_from < 1:
                continue

            normalized_kind = _normalize_opening_type(kind)
            default_sill, default_head = _opening_defaults(normalized_kind)
            openings.append(
                {
                    "id": raw.get("_id") or raw.get("_gap") or f"{wall.get('id', 'wall')}-opening-{index + 1}",
                    "type": normalized_kind,
                    "from": round(local_from, 2),
                    "to": round(local_to, 2),
                    "sill": float(raw.get("sill", default_sill)),
                    "head": float(raw.get("head", default_head)),
                    "confidence": "heuristic",
                }
            )

        bearing_from = wall.get("bearingFrom") or wall.get("bearing_from")
        bearing_status = (
            "reviewed"
            if bearing_from == "drawing"
            else "thickness_guess"
            if bearing_from == "inferred" or bearing_method in {"thickness", "cad"}
            else "color_heuristic"
            if bearing_method == "color"
            else "unknown"
        )
        wall_data = {
            "id": str(wall.get("id") or f"wall-{len(walls) + 1}"),
            "a": a,
            "b": b,
            "thickness": float(wall.get("t") or 120),
            "height": default_height,
            "bearing": bool(wall.get("bearing", False)),
            "bearing_status": bearing_status,
            "bearingFrom": bearing_from,
            "status": wall.get("status"),
            "flush": wall.get("flush"),
            "openings": openings,
        }
        walls.append({key: value for key, value in wall_data.items() if value is not None})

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



def run_cad_recognition(
    drawing_path: Path,
    output_dir: Path,
    project_name: str,
    page_number: int = 0,
    total_width_mm: float | None = None,
    total_height_mm: float | None = None,
    scale_mm_per_unit: float | None = None,
) -> tuple[HouseSpec, dict[str, Any], list[str]]:
    """Run the upstream vector-PDF/DXF parser and adapt its draft to HouseSpec v1."""
    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(CADVEC),
        str(drawing_path.resolve()),
        "--out",
        str(output_dir.resolve()),
        "--px",
        "24",
    ]
    if drawing_path.suffix.lower() == ".pdf":
        command.extend(["--page", str(page_number), "--dpi", "80"])
    if total_width_mm is not None:
        command.extend(["--total-width", str(total_width_mm)])
    if total_height_mm is not None:
        command.extend(["--total-height", str(total_height_mm)])
    if scale_mm_per_unit is not None:
        command.extend(["--scale", str(scale_mm_per_unit)])

    try:
        completed = subprocess.run(
            command,
            cwd=str(VENDOR_SCRIPTS),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RecognitionPipelineError(
            "cad_recognition_timeout", "CAD 矢量识别超过 90 秒。"
        ) from exc
    except OSError as exc:
        raise RecognitionPipelineError(
            "cad_recognition_unavailable", f"无法启动 CAD 识别程序：{exc}"
        ) from exc

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "未知 CAD 识别错误").strip()
        raise RecognitionPipelineError("cad_recognition_failed", detail[-1800:])

    cli_summary = _read_last_json_line(completed.stdout)
    try:
        draft = json.loads((output_dir / "draft.json").read_text(encoding="utf-8"))
        cad = json.loads((output_dir / "cad.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RecognitionPipelineError(
            "missing_cad_artifacts", "CAD 识别程序未生成完整的 draft.json / cad.json"
        ) from exc

    if not draft.get("walls"):
        raise RecognitionPipelineError(
            "no_cad_walls_detected", "没有从 CAD 图元中识别到墙体，请检查图层或改用图片识别路线。"
        )

    analysis = {
        "bearing_by": "cad",
        "mmPerPx": cad.get("mmPerUnit", 0),
        "scale_from": cad.get("scale_from", cli_summary.get("scale_from", "unknown")),
        "outline_mm": cad.get("outline_mm", cli_summary.get("outline_mm")),
        "scale_check": cad.get("scale_check", {}),
        "dims_px": {"cad": cad.get("dims") or []},
    }
    try:
        house_spec = build_house_spec(draft, analysis, project_name)
    except ValidationError as exc:
        raise RecognitionPipelineError(
            "invalid_cad_geometry", f"CAD 识别结果未通过几何校验：{exc.errors()[:5]}"
        ) from exc

    cad_preview = output_dir / "cad.png"
    if cad_preview.is_file():
        import shutil
        shutil.copyfile(cad_preview, output_dir / "analysis.png")

    scale_source = str(analysis.get("scale_from") or "unknown")
    warnings = [
        "CAD 矢量识别结果仍是结构初稿，交付前必须核对墙体、洞口和尺寸链。",
        "门窗类型由图元规则推断，门的开向和窗台高度仍需人工确认。",
        "承重墙分类不能代替结构专业判断，请以原始结构图和设计文件为准。",
    ]
    if "猜" in scale_source or "guess" in scale_source.lower():
        warnings.append(
            "图纸没有可靠比例或尺寸数字，识别程序按常见墙厚估算比例；请补充已知尺寸后重新识别。"
        )
    if drawing_path.suffix.lower() == ".dxf":
        warnings.append(
            "DXF 实际尺寸依赖文件中的 INSUNITS 单位设置；请用已知墙长核对模型比例，单位缺失的文件可能按毫米默认解释。"
        )
    conflicts = cli_summary.get("dim_conflicts") or []
    if conflicts:
        warnings.append(f"图纸尺寸标注存在 {len(conflicts)} 处矛盾，需要逐项核对。")
    dim_labels = cli_summary.get("dim_labels")
    if isinstance(dim_labels, str) and "/" in dim_labels:
        try:
            read_count, total_count = (int(value) for value in dim_labels.split("/", 1))
            if read_count < total_count:
                warnings.append(f"尺寸标注只确认了 {read_count}/{total_count} 段，未读出的标注需要人工补核。")
        except ValueError:
            pass
    if not house_spec.rooms:
        warnings.append("当前图纸没有识别到房间文字标签，房间名称需要人工补充。")

    summary = {
        "source_kind": "vector_pdf" if drawing_path.suffix.lower() == ".pdf" else "dxf",
        "wall_count": len(house_spec.walls),
        "opening_count": sum(len(wall.openings) for wall in house_spec.walls),
        "room_count": len(house_spec.rooms),
        "struct_count": len(draft.get("structs") or []),
        "bearing_method": "cad_rules",
        "bearing_review_required": True,
        "scale_mm_per_unit": cad.get("mmPerUnit"),
        "scale_source": scale_source,
        "estimated_plan_size_mm": cad.get("outline_mm"),
        "dimension_lines_detected": len(cad.get("dims") or []),
        "dimension_labels": dim_labels,
        "dimension_conflict_count": len(conflicts),
        "review_required": True,
    }
    return house_spec, summary, warnings
