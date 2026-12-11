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
      "bearing": true,
      "bearing_status": "thickness_guess",
      "bearingFrom": "inferred",
      "status": "new",
      "flush": "N",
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

Opening `from` and `to` are distances from wall endpoint `a`, measured along the wall segment in millimetres (not absolute world X/Y coordinates). They must satisfy 0 <= from < to <= wall length. For windows, sill/head define the vertical opening; for doors, sill defaults to zero. The backend schema rejects invalid or out-of-range openings; the viewer also applies defensive clamping so malformed demo data cannot create unbounded geometry.

Optional wall metadata includes bearing, bearing_status, bearingFrom, status (new/existing) and flush. The current v1 schema remains intentionally small; later versions will add room polygons/materials, aligned floors, stairs, furniture and richer source/review annotations.
