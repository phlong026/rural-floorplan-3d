# Rural Floorplan 3D

AI-powered floor-plan recognition and interactive Three.js 3D visualization for rural villa design.

乡墅户型图智能识别与三维展示系统。用户上传户型平面图后，系统逐步实现墙体、门窗、房间识别，转换为统一的 HouseSpec 数据，再生成可旋转、缩放、平移和切换透明度的 Three.js 三维户型模型。

## Project goals

1. **Recognize** floor-plan images and technical drawings.
2. **Normalize** recognition results into a stable, versioned HouseSpec schema.
3. **Visualize** the plan as an interactive 3D model with transparent-shell and white-model modes.
4. **Review** uncertain geometry instead of silently inventing dimensions or structural facts.
5. **Integrate** the standalone viewer into the rural-villa design platform after the POC is validated.

## MVP scope

### Phase 1 — 3D viewer POC

- Load a HouseSpec JSON document.
- Generate walls from millimetre-based centerline geometry and wall thickness.
- Respect door/window opening ranges and sill/head heights.
- Generate a base floor slab and optional room labels.
- Three.js renderer with transparent canvas background.
- White-model and transparent-shell display modes.
- Orbit, pan, zoom, reset camera, and responsive resizing.
- Demo HouseSpec fixture and browser build checks.

### Phase 2 — floor-plan recognition

- Evaluate and adapt the OpenCV recognition pipeline from [ZWD11/house-plan-designer](https://github.com/ZWD11/house-plan-designer).
- Support PNG/JPG first; add scanned PDF and vector PDF/DXF routes after the image path is validated.
- Extract wall candidates, dimensions, openings, and scale.
- Add confidence scores, overlays, and a human correction step.
- Never treat uncertain load-bearing-wall classification or guessed dimensions as verified facts.

### Phase 3 — rural-villa workflows

- Multi-floor alignment and stair connections.
- Furniture placement and room semantics.
- Roof and exterior-envelope inputs.
- Material presets, lighting, and presentation exports.
- Embed the viewer in the existing platform through a web view or H5 route.

## Architecture

```text
apps/
  web/                 Vue 3 + TypeScript + Vite + Three.js viewer
services/
  recognition/         Python + OpenCV recognition API (incremental)
packages/
  house-spec/          Shared HouseSpec schema and validation (planned extraction)
docs/
  architecture.md
  house-spec.md
```

Data flow:

```text
Floor-plan image / PDF / DXF
          |
          v
Recognition and scale estimation
          |
          v
Human review of uncertain geometry
          |
          v
Versioned HouseSpec JSON (millimetres)
          |
          v
Three.js geometry builder
          |
          v
Interactive 3D viewer
```

## Current implementation status

This repository starts as a clean, independent project. The first milestone is a small, maintainable 3D viewer—not a fork of the full house-plan editor.

The upstream `house-plan-designer` repository contains useful OpenCV scripts, HouseSpec documentation, and a bundled HTML designer. Its README states that the original TypeScript/Vite/Three.js designer source is maintained outside that repository. We will therefore reuse and adapt the recognition/data-contract ideas, and build an independently maintainable viewer unless the original source becomes available with suitable reuse permission.

## Development

The web app lives in `apps/web`:

```bash
cd apps/web
npm install
npm run dev
npm run typecheck
npm run build
```

The recognition service setup and API contract are documented in `services/recognition/README.md`.

## Engineering principles

- Millimetres are the source-of-truth unit in HouseSpec.
- Keep recognition, schema validation, geometry generation, and rendering separate.
- Preserve the original input image and recognition overlay for traceability.
- Record confidence and review status for inferred geometry.
- Avoid silent dimension guessing; request a known measurement or mark the scale as estimated.
- Keep the viewer lightweight and usable on desktop and mobile browsers.
- Add automated checks for schema parsing, geometry generation, and production builds.

## Upstream reference and attribution

The initial recognition research references [ZWD11/house-plan-designer](https://github.com/ZWD11/house-plan-designer), which declares an MIT License. Any source files copied or adapted from that project must retain the required copyright and license notices, and their provenance must be documented.

## License

This project is released under the MIT License. See [LICENSE](LICENSE).
