# 户型识别后端（MVP）

这是 Rural Floorplan 3D 的第一版独立识别服务。当前优先完成真实图纸进入系统、墙体候选识别、标准 HouseSpec 输出、人工确认和原图叠加图留存；前端暂时只保留轻量 Three.js 预览。

## 透明穿透预览接口

表单可选 `allow_estimated_scale=true`。未提供任何已知尺寸时，图片路线采用名义外轮廓宽度 12000 mm，仅生成比例预览，并返回 `scale_status=estimated_preview`。旧调用方式仍要求已知尺寸。该选项不是自动 OCR，不代表真实测量。响应新增 `preview_geometry`：由墙体围合推导的地面候选、内外墙角色、预览告警。HouseSpec v1 保持不变；确认校正后重新推导。

## 当前实现

- FastAPI HTTP 服务。
- JPG、JPEG、PNG、WebP 图片上传，调用 OpenCV 户型识别。
- PDF 优先尝试 CAD 矢量图元解析；不符合矢量图条件时，回退到指定页图片识别（默认第 0 页，200 DPI）。
- DXF 使用 ezdxf + 上游 CAD 几何识别脚本，按图层、线段、填充和尺寸标注提取墙体、洞口和房间标签。
- 图片路线提取墙体候选、墙体厚度、门窗断口候选和比例；CAD 路线直接读取矢量坐标，并尝试读取尺寸文字。
- 转换成项目 HouseSpec v1：毫米坐标、墙中心线、厚度、墙高、门窗洞口。
- 保存原图、识别叠加图、识别 JSON；图片路线额外保存墙体 mask，CAD 路线保存矢量底图。
- 提供识别结果查询、HouseSpec 查询和人工确认接口。
- 对上传大小、图片像素、PDF 页数、几何范围和开口位置做基础限制。

## 墙体识别回归评估

当有一份经过人工审核的 HouseSpec 作为标准答案时，可以比较算法输出的墙体召回率、准确率、F1、墙中线偏移和墙厚误差：

```bash
cd services/recognition
PYTHONPATH=. python tools/benchmark_walls.py expected.json actual.json --out benchmark-report.json
```

建议先积累 10–20 张经过人工审核的乡墅户型图作为回归集，再调整识别参数。每次改动都要比较 recall / precision / F1 和几何误差，避免某一类图纸改善却导致其他图纸退化。这个指标用于算法回归，不是结构安全或施工验收结论。

## 当前限制（必须明确）

1. 图片路线必须提供至少一个尺寸依据：户型总宽、总深或 mm/像素比例。当前图片路线还不能可靠地自动读取所有尺寸数字。未提供比例且未显式开启比例预览时 API 返回 scale_required。CAD 矢量 PDF 会尝试读取尺寸标注，DXF 会读取文件单位；读不到可靠比例时可能按常见墙厚估算，并在 warnings 中明确标记。
2. 当前图片路线主要识别墙体候选与墙体断口，尚未接入房间文字 OCR；CAD 矢量路线可以读取部分房间文字标签，但完整房间多边形、家具、楼梯语义仍需后续开发。承重墙结论不能作为自动交付结果。
3. 门窗类型由图像规则推断，仍需人工确认。承重墙只保留算法判断依据，不能用于结构安全结论。
4. CAD 矢量 PDF / DXF 已接入第一版识别，但复杂图层、异常填充、多楼层图纸和尺寸冲突仍需进一步回归验证。
5. 识别任务当前保存在本机文件系统，不包含用户认证、租户隔离、对象存储、队列和自动清理。不要在未增加鉴权、限流和持久化配置前直接暴露到公网。

## 本地运行

需要 Python 3.11。

~~~bash
cd services/recognition
python -m venv .venv
source .venv/bin/activate
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

健康检查：GET http://127.0.0.1:8000/healthz

Swagger：http://127.0.0.1:8000/docs

## API

### 创建识别任务

POST /api/v1/recognitions，multipart/form-data：

- file：图纸文件。
- total_width_mm：可选，图纸外轮廓总宽（毫米）。
- total_height_mm：可选，图纸外轮廓总深（毫米）。
- scale_mm_per_px：图片路线可选，已知每像素对应的毫米数。
- scale_mm_per_unit：CAD 矢量 PDF 可选，已知每图纸单位对应的毫米数。
- page_number：PDF 页码，从 0 开始，默认 0。

图片路线的总宽、总深、像素比例至少提供一项；矢量 PDF 可尝试自动读取尺寸标注，DXF 优先读取文件单位。可以同时提供总宽和总深进行比例一致性检查。

~~~bash
curl -X POST http://127.0.0.1:8000/api/v1/recognitions \\
  -F "file=@villa-floorplan.png" \\
  -F "total_width_mm=12000" \\
  -F "total_height_mm=10500"
~~~

成功后返回任务 ID、识别摘要、warnings、HouseSpec v1 和文件 URL。新任务状态为 needs_review，并不表示识别结果已经通过人工验收。CAD 识别还会提供 underlay 底图；识别叠加图统一通过 overlay 地址获取。

### 查询任务

GET /api/v1/recognitions/{id}

### 获取 HouseSpec

GET /api/v1/recognitions/{id}/house-spec

### 获取原图 / 识别叠加图 / mask

- GET /api/v1/recognitions/{id}/artifacts/source
- GET /api/v1/recognitions/{id}/artifacts/overlay
- GET /api/v1/recognitions/{id}/artifacts/mask（图片识别路线）
- GET /api/v1/recognitions/{id}/artifacts/underlay（CAD 底图路线）

### 人工确认

POST /api/v1/recognitions/{id}/confirm

请求体为完整、已校正的 HouseSpec：

~~~json
{
  "house_spec": {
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
          {"type": "window", "from": 1200, "to": 2600, "sill": 900, "head": 2400}
        ]
      }
    ],
    "rooms": []
  }
}
~~~

后端会校验墙体长度、墙厚、开口范围、开口重叠和洞口高度；通过后将任务状态改为 confirmed。

## 测试

~~~bash
cd services/recognition
pytest -q
~~~

## 上游来源与许可

图像与 CAD 识别复用了 ZWD11/house-plan-designer 的 scripts/analyze.py、scripts/imgio.py 与 scripts/cadvec.py，固定来源提交为 dd5a61070ea0a251fb13a141cd9a282be36fd292。上游采用 MIT License，原始版权和许可文件保存在 vendor/house_plan_designer/LICENSE，来源清单见 vendor/house_plan_designer/README.md。本服务适配层为本项目代码。
