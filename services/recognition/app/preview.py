"""Derived visualization geometry; never an independent measurement of a building."""
from __future__ import annotations

import math
import cv2
import numpy as np
from .models import HouseSpec


def build_preview_geometry(spec: HouseSpec) -> dict:
    """Infer closed spaces and exterior/interior wall candidates.

    Use full wall bands (including opening centerlines) for segmentation.
    Do not artificially close a missing perimeter or invent a bounding-box floor.
    """
    walls = spec.walls
    result = {"version": 1, "regions": [], "roof": "not_modeled",
              "wall_roles": [{"wall_id": w.id, "role": "unknown"} for w in walls],
              "warnings": []}
    if not walls:
        return result
    min_x = min(min(w.a[0], w.b[0]) for w in walls)
    max_x = max(max(w.a[0], w.b[0]) for w in walls)
    min_y = min(min(w.a[1], w.b[1]) for w in walls)
    max_y = max(max(w.a[1], w.b[1]) for w in walls)
    margin = max(w.thickness for w in walls) + 200
    ox, oy = min_x - margin, min_y - margin
    span_x, span_y = max_x - min_x + 2 * margin, max_y - min_y + 2 * margin
    if not all(math.isfinite(v) for v in (span_x, span_y, ox, oy)) or max(span_x, span_y) > 1_000_000:
        result["warnings"].append("户型范围异常，未生成地面候选区域。")
        return result
    # Bound processing size, independent of input physical dimensions.
    step = max(20.0, max(span_x, span_y) / 1200)
    width, height = math.ceil(span_x / step) + 3, math.ceil(span_y / step) + 3

    def px(p):
        return round((p[0] - ox) / step), round((p[1] - oy) / step)

    def mm(p):
        return [round(ox + float(p[0]) * step, 2), round(oy + float(p[1]) * step, 2)]

    mask = np.zeros((height, width), dtype=np.uint8)
    for w in walls:
        cv2.line(mask, px(w.a), px(w.b), 1, max(1, round(w.thickness / step)), cv2.LINE_8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        (mask == 0).astype(np.uint8), connectivity=4
    )
    outside = set(map(int, np.unique(np.concatenate(
        (labels[0], labels[-1], labels[:, 0], labels[:, -1])
    )))) - {0}

    def label_at(p):
        x, y = px(p)
        return int(labels[y, x]) if 0 <= x < width and 0 <= y < height else -1

    def ring(contour, x, y):
        pts = cv2.approxPolyDP(contour, 1.0, True).reshape(-1, 2)
        return [mm((u + x, v + y)) for u, v in pts]

    named = {}
    for room in spec.rooms:
        named.setdefault(label_at(room.at), []).append(room.name)
    regions, interior = [], set()
    for k in range(1, count):
        if k in outside:
            continue
        x, y, w, h, area = map(int, stats[k])
        if area * step ** 2 < 500_000 or min(w, h) < 3:
            continue
        if len(regions) >= 300:
            result["warnings"].append("闭合区域过多，仅保留前 300 个候选。")
            break
        local = (labels[y:y+h, x:x+w] == k).astype(np.uint8)
        contours, hierarchy = cv2.findContours(local, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is None:
            continue
        parents = hierarchy[0][:, 3]
        outer = [i for i, p in enumerate(parents) if p == -1]
        if len(outer) != 1:
            continue
        outline = ring(contours[outer[0]], x, y)
        if len(outline) < 3:
            continue
        holes = [ring(c, x, y) for i, c in enumerate(contours) if parents[i] == outer[0]]
        _, _, _, p = cv2.minMaxLoc(cv2.distanceTransform(np.pad(local, 1), cv2.DIST_L2, 3))
        regions.append({
            "id": f"region-{len(regions)+1}", "outline": outline,
            "holes": [h for h in holes if len(h) >= 3],
            "at": mm((p[0] + x - 1, p[1] + y - 1)),
            "label": " / ".join(named[k]) if named.get(k) else f"空间 {len(regions)+1}",
            "label_source": "drawing_label" if named.get(k) else "unnamed_region",
            "area_m2_estimate": round(area * step ** 2 / 1_000_000, 2),
        })
        interior.add(k)

    roles = []
    for w in walls:
        dx, dy = w.b[0] - w.a[0], w.b[1] - w.a[1]
        length = math.hypot(dx, dy)
        nx, ny = -dy / length, dx / length
        offset = w.thickness / 2 + 2.5 * step
        ext = inner = 0
        for t in (0.15, 0.325, 0.5, 0.675, 0.85):
            x, y = w.a[0] + t * dx, w.a[1] + t * dy
            a, b = label_at((x + nx*offset, y + ny*offset)), label_at((x - nx*offset, y - ny*offset))
            if (a in outside and b in interior) or (b in outside and a in interior):
                ext += 1
            elif a in interior and b in interior:
                inner += 1
        role = "exterior" if ext >= 2 and ext >= inner else ("interior" if inner >= 2 else "unknown")
        roles.append({"wall_id": w.id, "role": role})
    result.update(regions=regions, wall_roles=roles)
    result["warnings"].append(
        "地面是围合墙体推导的候选区域，阳台、露台和楼梯洞口可能不完整，需核对原图。"
        if regions else "没有可靠闭合的空间，只显示识别出的墙与门窗，不生成虚假的矩形地板。"
    )
    if any(r["role"] == "unknown" for r in roles):
        result["warnings"].append("部分墙体内外属性不明，透明模式下按半透明预览。")
    return result
