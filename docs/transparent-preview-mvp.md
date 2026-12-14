# Phase 1: floor-plan image → transparent interactive 3D

- Select a floor plan and immediately submit it to the actual FastAPI recognition endpoint. Do not substitute the demo after recognition fails.
- Minimal viewer, default exterior opacity 28%, adjustable 0–100%, independent interior walls, no roof by default, orbit/pan/zoom/reset. Three.js and its controls are bundled with npm; no CDN script dependency.
- Generate generic frames, leaves and glazing at recognized opening candidates. Opening heights, component subtype and frame dimensions remain provisional.
- Generate floor candidates from bounded wall regions, including concave outlines and detected holes; never invent a bounding-box floor for an incomplete perimeter.
- Unclassified walls use the transparent material in preview; show review warnings.
- No full design editor, custom furniture placement, multi-floor reconstruction or fabricated roof geometry. Stair, railing, balcony, terrace and other component recognition remain separate work.

POST /api/v1/recognitions: existing validated HouseSpec v1 plus derived preview_geometry v1 (regions, wall roles, roof=not_modeled, warnings).
If no known raster dimensions are supplied, allow_estimated_scale=true opts in to a nominal 12000 mm detected-outline width. It is not OCR or measured scale. The result is explicitly marked estimated_preview. Old clients retain the known-scale requirement.

Local launch: install recognition requirements, run python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 from services/recognition; run npm install and npm run dev from apps/web. The local frontend proxies /api. Keep the backend private until deployment controls and authentication are implemented.

Acceptance: actual API upload returns HouseSpec; real browser initializes WebGL; exterior opacity changes without rebuilding or losing door/window/floor meshes; camera fits input bounds. The CI browser smoke sends a synthetic plan through the live API. Geometry tests cover doors, windows, opacity and irregular floor outlines. Real rural-villa accuracy, detailed stairs and terrace reconstruction, and mobile-device verification remain mandatory before claiming complete or production-ready results.
