# Rural Floorplan 3D

AI-powered floor-plan recognition and interactive Three.js 3D visualization for rural villa design.

乡墅户型图智能识别与三维展示系统。用户上传户型平面图后，识别服务提取墙体和开口候选，转换为统一的 HouseSpec 数据，再由 Three.js 生成可旋转、缩放、平移和切换透明度的三维户型模型。

## Current implementation

- **Recognition backend:** FastAPI + OpenCV; JPG, PNG, WebP and rasterized PDF input.
- **Geometry contract:** versioned HouseSpec v1 with millimetre coordinates.
- **3D viewer:** Vue 3 + TypeScript + Vite + Three.js; white model and transparent shell modes.
- **Review:** recognition results remain in needs_review until a corrected HouseSpec is submitted.
- **Tests:** backend schema/API tests and web production build in GitHub Actions.

The current recognizer requires at least one known scale input (total width, total depth, or mm per pixel). Automatic reading of dimension numerals, room-name OCR, CAD vector parsing and multi-floor semantic reconstruction are not yet implemented.

## Architecture

~~~text
Input image / PDF
       |
       v
FastAPI upload and normalization
       |
       v
OpenCV wall/opening candidate extraction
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
services/recognition/vendor/       Pinned upstream OpenCV recognizer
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

The API returns a recognition ID, candidate HouseSpec, warnings and URLs for the original image, recognition overlay and wall mask. See services/recognition/README.md for the full API contract.

## Roadmap

1. Improve wall-junction geometry, opening recognition and scale estimation.
2. Add OCR for dimension labels and room names, with confidence and review overlays.
3. Add vector PDF and DXF parsing.
4. Add polygonal room boundaries, floor alignment, stairs and multi-storey villa support.
5. Add furniture, roof, exterior envelope and presentation materials.
6. Integrate the viewer into the existing rural-villa platform after the POC is validated.

## Upstream reference and attribution

The initial image-recognition implementation vendors scripts/analyze.py and scripts/imgio.py from [ZWD11/house-plan-designer](https://github.com/ZWD11/house-plan-designer), pinned to commit dd5a61070ea0a251fb13a141cd9a282be36fd292. The upstream project declares an MIT License. The original license is retained at services/recognition/vendor/house_plan_designer/LICENSE.

## License

This project is released under the MIT License. See LICENSE.
