# Architecture

## Boundaries

- **Recognition service**: image/CAD parsing, scale estimation, confidence and source overlays.
- **HouseSpec**: versioned, millimetre-based geometry contract shared by services and viewer.
- **Geometry builder**: deterministic conversion from validated HouseSpec to Three.js meshes.
- **Viewer**: camera, display modes, selection and presentation controls.

## Data flow

```text
Input drawing -> recognition candidates -> scale + geometry validation
             -> review/confirmation -> HouseSpec -> Three.js geometry -> viewer
```

Recognition must not directly create Three.js objects. The geometry builder consumes only validated HouseSpec data.

## MVP decisions

- World coordinates use millimetres in HouseSpec; the renderer converts to metres.
- Each wall is a centerline segment with thickness and height.
- Openings are measured along the wall's local axis. The first implementation splits the wall into solid spans around each opening; it does not yet model lintels, frames, or door leaves.
- Canvas background transparency and wall-material transparency are independent controls.
- OrbitControls provides orbit, pan and zoom. Touch support is provided by Three.js controls.

## Future

- Multi-floor building model with shared coordinate alignment.
- Polygonal room/floor surfaces and non-rectangular slabs.
- More robust wall junction union and opening boolean geometry.
- GLTF furniture library, roof/exterior model and export pipeline.
