# 户型识别后端（MVP）

这是 Rural Floorplan 3D 的第一版独立识别服务。当前优先完成真实图纸进入系统、墙体候选识别、标准 HouseSpec 输出、人工确认和原图叠加图留存；前端暂时只保留轻量 Three.js 预览。

## 当前实现

- FastAPI HTTP 服务。
- JPG、JPEG、PNG、WebP 上传。
- PDF 指定页渲染成图片后进入识别流程（默认第 0 页，200 DPI）。
- 调用上游 OpenCV 户型识别脚本，提取墙体候选、墙体厚度、门窗断口候选和比例。
- 转换成项目 HouseSpec v1：毫米坐标、墙中心线、厚度、墙高、门窗洞口。
- 保存原图、识别叠加图、墙体 mask 和识别 JSON。
- 提供识别结果查询、HouseSpec 查询和人工确认接口。
- 对上传大小、图片像素、PDF 页数、几何范围和开口位置做基础限制。

## 当前限制（必须明确）

1. 当前必须提供至少一个尺寸依据：户型总宽、总深或 mm/像素比例。上游识别脚本会检测尺寸线刻度，但目前不会可靠地自动读出所有尺寸数字。未提供比例时 API 返回 scale_required，不会静默猜测建筑尺寸。
2. 当前只识别墙体候选与墙体断口。房间名称、完整房间多边形、家具、楼梯语义、承重墙结论还没有达到自动交付标准。
3. 门窗类型由图像规则推断，仍需人工确认。承重墙只保留算法判断依据，不能用于结构安全结论。
4. PDF 当前按所选页栅格化；CAD 矢量 PDF 和 DXF 的原生几何解析将在下一阶段接入。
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
- scale_mm_per_px：可选，已知每像素对应的毫米数。
- page_number：PDF 页码，从 0 开始，默认 0。

总宽、总深、比例至少提供一项；可以同时提供总宽和总深进行比例一致性检查。

~~~bash
curl -X POST http://127.0.0.1:8000/api/v1/recognitions \\
  -F "file=@villa-floorplan.png" \\
  -F "total_width_mm=12000" \\
  -F "total_height_mm=10500"
~~~

成功后返回任务 ID、识别摘要、warnings、HouseSpec v1 和文件 URL。新任务状态为 needs_review，并不表示识别结果已经通过人工验收。

### 查询任务

GET /api/v1/recognitions/{id}

### 获取 HouseSpec

GET /api/v1/recognitions/{id}/house-spec

### 获取原图 / 识别叠加图 / mask

- GET /api/v1/recognitions/{id}/artifacts/source
- GET /api/v1/recognitions/{id}/artifacts/overlay
- GET /api/v1/recognitions/{id}/artifacts/mask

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

墙体图像识别复用了 ZWD11/house-plan-designer 的 scripts/analyze.py 与 scripts/imgio.py，固定来源提交为 dd5a61070ea0a251fb13a141cd9a282be36fd292。上游采用 MIT License，原始版权和许可文件保存在 vendor/house_plan_designer/LICENSE。本服务适配层为本项目代码。
