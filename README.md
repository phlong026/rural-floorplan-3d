# Rural Floorplan 3D

AI-powered floor-plan recognition and interactive Three.js 3D visualization for rural villa design.

乡墅户型图智能识别与三维展示系统。用户上传户型平面图后，识别服务提取墙体和开口候选，转换为统一的 HouseSpec 数据，再由 Three.js 生成可旋转、缩放、平移和切换透明度的三维户型模型。

## Current implementation

- **Recognition backend:** FastAPI + OpenCV for images; CAD vector PDF and DXF parsing via the vendored CAD geometry pipeline.
- **Geometry contract:** versioned HouseSpec v1 with millimetre coordinates.
- **3D viewer:** Vue 3 + TypeScript + Vite + Three.js; white model and transparent shell modes.
- **Review:** recognition results remain in needs_review until a corrected HouseSpec is submitted.
- **Tests:** backend schema/API tests and web production build in GitHub Actions.

The image recognizer requires at least one known scale input (total width, total depth, or mm per pixel). Vector PDF attempts dimension-label parsing and DXF reads drawing units; unreliable or inferred scales are marked for review. Room-name OCR improvements and multi-floor semantic reconstruction remain future work.

## Architecture

~~~text
Input image / scanned PDF / vector PDF / DXF
       |
       v
FastAPI upload and format routing
       |
       +--> OpenCV raster wall/opening candidate extraction
       |
       +--> CAD vector geometry and dimension parsing
       |
       v
HouseSpec v1 + source overlay + review warnings
       |
       v
Human correction / confirmation
       |
       v
Three.js geometry builder and interactive viewer
~~~

## Repository layout

~~~text
apps/web/                         Vue 3 + TypeScript + Three.js viewer
services/recognition/app/          FastAPI API, HouseSpec validation and adapter
services/recognition/vendor/       Pinned upstream OpenCV and CAD recognizers
services/recognition/tests/        Backend tests, including synthetic image E2E
docs/                              Architecture and HouseSpec contract
~~~

## Run locally

### Recognition backend

Requires Python 3.11.

~~~bash
cd services/recognition
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

API docs: http://127.0.0.1:8000/docs

### Three.js viewer

~~~bash
cd apps/web
npm install
npm run dev
npm run typecheck
npm run build
~~~

## Recognition API quick start

~~~bash
curl -X POST http://127.0.0.1:8000/api/v1/recognitions \\
  -F "file=@villa-floorplan.png" \\
  -F "total_width_mm=12000"
~~~

The API returns a recognition ID, candidate HouseSpec, warnings and artifact URLs. Image recognition provides a wall mask; CAD recognition provides its vector underlay. See services/recognition/README.md for the full API contract.

## Roadmap

1. Improve image scale estimation, dimension-label OCR and room-name recognition.
2. Build regression fixtures for varied CAD layers, complex vector PDFs and DXF unit settings.
3. Add polygonal room boundaries, floor alignment, stairs and multi-storey villa support.
4. Add furniture, roof, exterior envelope and presentation materials.
5. Integrate the viewer into the existing rural-villa platform after the POC is validated.

## Upstream reference and attribution

The image and CAD recognition implementation vendors scripts/analyze.py, scripts/imgio.py and scripts/cadvec.py from [ZWD11/house-plan-designer](https://github.com/ZWD11/house-plan-designer), pinned to commit dd5a61070ea0a251fb13a141cd9a282be36fd292. The upstream project declares an MIT License. The original license is retained at services/recognition/vendor/house_plan_designer/LICENSE.

## License

This project is released under the MIT License. See LICENSE.
