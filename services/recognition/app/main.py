from __future__ import annotations

import asyncio
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from io import BytesIO
from math import ceil, sqrt
from pathlib import Path
from typing import Any

import fitz
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import ConfirmRequest
from .preview import build_preview_geometry
from .pipeline import (
    RecognitionPipelineError,
    run_cad_recognition,
    run_recognition,
)


SERVICE_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.getenv("RECOGNITION_DATA_DIR", SERVICE_ROOT / "data"))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))
MAX_IMAGE_PIXELS = int(os.getenv("MAX_IMAGE_PIXELS", "24000000"))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "20"))
MAX_REQUEST_BODY_BYTES = MAX_UPLOAD_BYTES + 1024 * 1024
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".dxf"}
DATA_ROOT.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Rural Floorplan Recognition API",
    version="0.2.0",
    description="乡墅户型图识别服务：图片 / PDF / DXF 预处理、墙体候选提取、HouseSpec 标准化与人工确认。",
)

cors_origins = [
    value.strip()
    for value in os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173").split(",")
    if value.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class RequestBodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    """Reject oversized requests while ASGI is receiving the body, before multipart parsing."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                if int(raw_length) > self.max_bytes:
                    response = JSONResponse(
                        status_code=413,
                        content={"detail": "请求体超过允许大小"},
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content={"detail": "无效的 Content-Length"},
                )
                await response(scope, receive, send)
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise RequestBodyTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestBodyTooLarge:
            response = JSONResponse(
                status_code=413,
                content={"detail": "请求体超过允许大小"},
            )
            await response(scope, receive, send)


app.add_middleware(RequestBodyLimitMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)


def _recognition_dir(recognition_id: str) -> Path:
    try:
        safe_id = str(uuid.UUID(recognition_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="识别任务不存在") from exc
    directory = DATA_ROOT / safe_id
    if not directory.is_dir():
        raise HTTPException(status_code=404, detail="识别任务不存在")
    return directory


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


def _validate_raster_scale(
    total_width_mm: float | None,
    total_height_mm: float | None,
    scale_mm_per_px: float | None,
) -> None:
    if not any(
        value is not None
        for value in (total_width_mm, total_height_mm, scale_mm_per_px)
    ):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "scale_required",
                "message": "图片识别当前需要户型总宽、总深或已知 mm/像素比例中的至少一项。CAD 矢量图可尝试自动读取尺寸标注。",
            },
        )
    if total_width_mm is not None and not 1000 <= total_width_mm <= 100000:
        raise HTTPException(status_code=422, detail="总宽必须在 1000 至 100000 mm 之间")
    if total_height_mm is not None and not 1000 <= total_height_mm <= 100000:
        raise HTTPException(status_code=422, detail="总深必须在 1000 至 100000 mm 之间")
    if scale_mm_per_px is not None and not 0.01 <= scale_mm_per_px <= 100:
        raise HTTPException(status_code=422, detail="mm/像素比例必须在 0.01 至 100 之间")


def _validate_cad_scale(
    total_width_mm: float | None,
    total_height_mm: float | None,
    scale_mm_per_unit: float | None,
) -> None:
    if total_width_mm is not None and not 1000 <= total_width_mm <= 100000:
        raise HTTPException(status_code=422, detail="总宽必须在 1000 至 100000 mm 之间")
    if total_height_mm is not None and not 1000 <= total_height_mm <= 100000:
        raise HTTPException(status_code=422, detail="总深必须在 1000 至 100000 mm 之间")
    if scale_mm_per_unit is not None and not 0.01 <= scale_mm_per_unit <= 1000:
        raise HTTPException(status_code=422, detail="CAD 单位换算比例必须在 0.01 至 1000 mm/单位之间")


def _normalize_raster(content: bytes, destination: Path) -> tuple[int, int]:
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
        with Image.open(BytesIO(content)) as image:
            image = ImageOps.exif_transpose(image)
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=413,
                    detail=f"图片像素超过限制（最多 {MAX_IMAGE_PIXELS:,} 像素）",
                )
            normalized = image.convert("RGB")
            try:
                normalized.save(destination, format="PNG", optimize=True)
            finally:
                normalized.close()
            return width, height
    except HTTPException:
        raise
    except Image.DecompressionBombError as exc:
        raise HTTPException(status_code=413, detail="图片解压后的像素数量超过安全限制") from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(status_code=415, detail="文件不是有效的 JPG、PNG 或 WebP 图片") from exc


def _pdf_page_count(content: bytes, page_number: int) -> int:
    try:
        document = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise HTTPException(status_code=415, detail="无法读取 PDF 文件") from exc
    try:
        if document.page_count < 1 or document.page_count > MAX_PDF_PAGES:
            raise HTTPException(
                status_code=422,
                detail=f"PDF 页数必须在 1 至 {MAX_PDF_PAGES} 页之间",
            )
        if page_number < 0 or page_number >= document.page_count:
            raise HTTPException(status_code=422, detail="指定的 PDF 页码不存在")
        page_rect = document.load_page(page_number).rect
        # CAD vector underlays use 80 DPI; raster fallback performs a separate 200 DPI check.
        estimated_width = ceil(page_rect.width * 80 / 72)
        estimated_height = ceil(page_rect.height * 80 / 72)
        if estimated_width * estimated_height > MAX_IMAGE_PIXELS:
            raise HTTPException(
                status_code=413,
                detail=f"PDF 页面在 80 DPI 下预计超过像素限制（最多 {MAX_IMAGE_PIXELS:,} 像素）",
            )
        return document.page_count
    finally:
        document.close()


def _render_pdf(
    content: bytes, destination: Path, page_number: int
) -> tuple[int, int, int]:
    page_count = _pdf_page_count(content, page_number)
    document = fitz.open(stream=content, filetype="pdf")
    try:
        page = document.load_page(page_number)
        page_rect = page.rect
        page_area_points = max(1.0, page_rect.width * page_rect.height)
        safe_dpi = min(200, int(72 * sqrt(MAX_IMAGE_PIXELS / page_area_points)))
        if safe_dpi < 72:
            raise HTTPException(
                status_code=413,
                detail=f"PDF 页面在 72 DPI 下仍超过像素限制（最多 {MAX_IMAGE_PIXELS:,} 像素）",
            )
        estimated_width = ceil(page_rect.width * safe_dpi / 72)
        estimated_height = ceil(page_rect.height * safe_dpi / 72)
        if estimated_width * estimated_height > MAX_IMAGE_PIXELS:
            raise HTTPException(
                status_code=413,
                detail=f"PDF 页面预计渲染后超过像素限制（最多 {MAX_IMAGE_PIXELS:,} 像素）",
            )
        pixmap = page.get_pixmap(
            matrix=fitz.Matrix(safe_dpi / 72, safe_dpi / 72), alpha=False
        )
        pixmap.save(str(destination))
        return pixmap.width, pixmap.height, page_count
    finally:
        document.close()


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "recognition", "version": app.version}


@app.post("/api/v1/recognitions", status_code=201)
async def create_recognition(
    file: UploadFile = File(...),
    total_width_mm: float | None = Form(default=None),
    total_height_mm: float | None = Form(default=None),
    scale_mm_per_px: float | None = Form(default=None),
    scale_mm_per_unit: float | None = Form(default=None),
    page_number: int = Form(default=0),
    allow_estimated_scale: bool = Form(default=False),
) -> dict[str, Any]:
    filename = Path(file.filename or "floorplan").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=415,
            detail="当前支持 JPG、PNG、WebP、PDF 和 DXF 文件。",
        )
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制（最多 {MAX_UPLOAD_BYTES // (1024 * 1024)} MB）",
        )
    if not content:
        raise HTTPException(status_code=400, detail="上传文件为空")

    estimated = allow_estimated_scale and all(
        v is None for v in (total_width_mm, total_height_mm, scale_mm_per_px, scale_mm_per_unit)
    )
    raster_width = 12000.0 if estimated else total_width_mm
    if suffix in {".jpg", ".jpeg", ".png", ".webp"}:
        _validate_raster_scale(raster_width, total_height_mm, scale_mm_per_px)
    else:
        _validate_cad_scale(total_width_mm, total_height_mm, scale_mm_per_unit)

    recognition_id = str(uuid.uuid4())
    directory = DATA_ROOT / recognition_id
    directory.mkdir(parents=True, exist_ok=False)
    source_path = directory / f"source{suffix}"
    normalized_path = directory / "input.png"
    source_path.write_bytes(content)
    output_dir = directory / "analysis"

    try:
        project_name = Path(filename).stem[:100] or "未命名户型"
        page_count = None
        width = None
        height = None
        input_kind = suffix.lstrip(".")
        warnings: list[str]

        if suffix == ".dxf":
            mime_type = "application/dxf"
            house_spec, summary, warnings = await asyncio.to_thread(
                run_cad_recognition,
                source_path,
                output_dir,
                project_name,
                page_number,
                total_width_mm,
                total_height_mm,
                scale_mm_per_unit,
            )
            input_kind = "dxf"
        elif suffix == ".pdf":
            mime_type = "application/pdf"
            page_count = _pdf_page_count(content, page_number)
            try:
                house_spec, summary, warnings = await asyncio.to_thread(
                    run_cad_recognition,
                    source_path,
                    output_dir,
                    project_name,
                    page_number,
                    total_width_mm,
                    total_height_mm,
                    scale_mm_per_unit,
                )
                input_kind = "vector_pdf"
            except RecognitionPipelineError as cad_error:
                if cad_error.code not in {"cad_recognition_failed", "no_cad_walls_detected"}:
                    raise
                shutil.rmtree(output_dir, ignore_errors=True)
                _validate_raster_scale(raster_width, total_height_mm, scale_mm_per_px)
                width, height, page_count = _render_pdf(content, normalized_path, page_number)
                house_spec, summary, warnings = await asyncio.to_thread(
                    run_recognition,
                    normalized_path,
                    output_dir,
                    project_name,
                    raster_width,
                    total_height_mm,
                    scale_mm_per_px,
                )
                warnings.append("该 PDF 未能按 CAD 矢量图元完整解析，已回退为图片识别路线。")
                input_kind = "rasterized_pdf"
        else:
            mime_type = file.content_type or "image/*"
            width, height = _normalize_raster(content, normalized_path)
            house_spec, summary, warnings = await asyncio.to_thread(
                run_recognition,
                normalized_path,
                output_dir,
                project_name,
                raster_width,
                total_height_mm,
                scale_mm_per_px,
            )
            input_kind = "raster_image"

        if estimated and input_kind in {"raster_image", "rasterized_pdf"}:
            summary["scale_status"] = "estimated_preview"
            summary["scale_source"] = "nominal_detected_width_12000mm"
            warnings.append("未提供已知尺寸：采用名义外轮廓宽度 12000 mm 生成比例预览，尺寸并非真实测量，不能用于报价或施工。")
        elif input_kind in {"raster_image", "rasterized_pdf"}:
            summary["scale_status"] = "user_calibrated"
        else:
            summary["scale_status"] = "cad_review_required"
        preview = await asyncio.to_thread(build_preview_geometry, house_spec)
        warnings.extend(preview["warnings"])

        artifact_urls = {
            "source": f"/api/v1/recognitions/{recognition_id}/artifacts/source",
            "overlay": f"/api/v1/recognitions/{recognition_id}/artifacts/overlay",
        }
        if (output_dir / "mask.png").is_file():
            artifact_urls["mask"] = f"/api/v1/recognitions/{recognition_id}/artifacts/mask"
        if (output_dir / "underlay.png").is_file():
            artifact_urls["underlay"] = f"/api/v1/recognitions/{recognition_id}/artifacts/underlay"

        result: dict[str, Any] = {
            "id": recognition_id,
            "status": "needs_review",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source": {
                "filename": filename,
                "mime_type": mime_type,
                "input_kind": input_kind,
                "width_px": width,
                "height_px": height,
                "pdf_page_number": page_number if suffix == ".pdf" else None,
                "pdf_page_count": page_count,
            },
            "recognition": summary,
            "warnings": warnings,
            "preview_geometry": preview,
            "house_spec": house_spec.model_dump(
                mode="json", by_alias=True, exclude_none=True
            ),
            "artifacts": artifact_urls,
        }
        _write_json(directory / "result.json", result)
        return result
    except HTTPException:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    except RecognitionPipelineError as exc:
        shutil.rmtree(directory, ignore_errors=True)
        raise HTTPException(
            status_code=422,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except Exception:
        shutil.rmtree(directory, ignore_errors=True)
        raise


@app.get("/api/v1/recognitions/{recognition_id}")
def get_recognition(recognition_id: str) -> dict[str, Any]:
    directory = _recognition_dir(recognition_id)
    result_path = directory / "result.json"
    if not result_path.is_file():
        raise HTTPException(status_code=404, detail="识别任务结果不存在")
    return json.loads(result_path.read_text(encoding="utf-8"))


@app.get("/api/v1/recognitions/{recognition_id}/house-spec")
def get_house_spec(recognition_id: str) -> dict[str, Any]:
    result = get_recognition(recognition_id)
    return result["house_spec"]


@app.post("/api/v1/recognitions/{recognition_id}/confirm")
def confirm_recognition(
    recognition_id: str, payload: ConfirmRequest
) -> dict[str, Any]:
    directory = _recognition_dir(recognition_id)
    result_path = directory / "result.json"
    if not result_path.is_file():
        raise HTTPException(status_code=404, detail="识别任务结果不存在")
    result = json.loads(result_path.read_text(encoding="utf-8"))
    result["house_spec"] = payload.house_spec.model_dump(
        mode="json", by_alias=True, exclude_none=True
    )
    result["preview_geometry"] = build_preview_geometry(payload.house_spec)
    result["status"] = "confirmed"
    result["review"] = {
        "status": "confirmed",
        "confirmed_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_json(result_path, result)
    return result


@app.get("/api/v1/recognitions/{recognition_id}/artifacts/{artifact_name}")
def get_artifact(recognition_id: str, artifact_name: str) -> FileResponse:
    directory = _recognition_dir(recognition_id)
    artifact_map = {
        "source": (next(iter(sorted(directory.glob("source.*"))), None), None),
        "overlay": (directory / "analysis" / "analysis.png", "image/png"),
        "mask": (directory / "analysis" / "mask.png", "image/png"),
        "underlay": (directory / "analysis" / "underlay.png", "image/png"),
    }
    if artifact_name not in artifact_map:
        raise HTTPException(status_code=404, detail="文件不存在")
    path, media_type = artifact_map[artifact_name]
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(path, media_type=media_type, filename=path.name)
