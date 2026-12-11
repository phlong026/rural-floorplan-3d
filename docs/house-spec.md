# HouseSpec v1 (initial contract)

All dimensions and coordinates are millimetres. Coordinates are in the plan's XY plane; the viewer maps plan X/Y to Three.js X/Z and height to Three.js Y.

```json
{
  "version": 1,
  "name": "Demo floor",
  "units": "mm",
  "height": 3000,
  "walls": [
    {
      "id": "wall-north",
      "a": [0, 0],
      "b": [6000, 0],
      "thickness": 240,
      "height": 3000,
      "openings": [
        { "id": "window-1", "type": "window", "from": 1200, "to": 3000, "sill": 900, "head": 2400 }
      ]
    }
  ],
  "rooms": [
    { "id": "living", "name": "Living room", "at": [3000, 2000] }
  ]
}
```

Opening `from` and `to` are distances from wall endpoint `a`, in millimetres. They must satisfy 0 <= from < to <= wall length. For windows, sill/head define the vertical opening; for doors, sill defaults to zero. Invalid or out-of-range openings are ignored by the renderer only after validation reports them; production ingestion must reject invalid geometry.

This is a deliberately small initial schema. A later schema migration will add bearing-wall confidence, room polygons/materials, floors, stairs, furniture, source image metadata and review annotations.
