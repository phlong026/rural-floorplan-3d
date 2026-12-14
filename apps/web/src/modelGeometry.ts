import * as THREE from 'three'
import type { HouseSpec, WallSpec } from './houseSpec'
import type { Point, PreviewGeometry } from './previewGeometry'

export type DisplayMode = 'white' | 'transparent'
const MM = 0.001

export function buildFloorplanModel(spec: HouseSpec, preview: PreviewGeometry) {
  const root = new THREE.Group()
  root.name = 'floorplan-model'
  const walls = new THREE.Group(), components = new THREE.Group(), floors = new THREE.Group()
  walls.name = 'walls'; components.name = 'openings'; floors.name = 'floors'
  root.add(walls, components, floors)

  const exterior = new THREE.MeshStandardMaterial({ color: 0xc9dce8, roughness: 0.75 })
  const interior = new THREE.MeshStandardMaterial({ color: 0xf2f1ed, roughness: 0.9 })
  const frame = new THREE.MeshStandardMaterial({ color: 0x4d6573, roughness: 0.55 })
  const leaf = new THREE.MeshStandardMaterial({ color: 0xb99d7c, roughness: 0.82 })
  const glass = new THREE.MeshStandardMaterial({
    color: 0x82c6e8, transparent: true, opacity: 0.28, depthWrite: false, roughness: 0.25
  })
  const floor = new THREE.MeshStandardMaterial({ color: 0xd4c9b6, roughness: 0.96 })
  const roles = new Map(preview.wall_roles.map(item => [item.wall_id, item.role]))
  const stats = { wallMeshes: 0, doors: 0, windows: 0, floors: 0 }

  function wallParts(wall: WallSpec) {
    const dx = wall.b[0] - wall.a[0], dz = wall.b[1] - wall.a[1]
    const length = Math.hypot(dx, dz), height = wall.height ?? spec.height
    if (!Number.isFinite(length) || length <= 0 || height <= 0 || wall.thickness <= 0) return
    const angle = Math.atan2(dz, dx)
    const wallGroup = new THREE.Group(), openingGroup = new THREE.Group()
    for (const g of [wallGroup, openingGroup]) {
      g.position.set(wall.a[0] * MM, 0, wall.a[1] * MM)
      g.rotation.y = -angle
      g.userData.wallId = wall.id
    }
    walls.add(wallGroup); components.add(openingGroup)
    const mat = roles.get(wall.id) === 'interior' ? interior : exterior
    function box(group: THREE.Group, material: THREE.Material, x0: number, x1: number,
                 y0: number, y1: number, depth: number, name: string) {
      if (x1-x0<1 || y1-y0<1 || depth<1) return
      const mesh = new THREE.Mesh(new THREE.BoxGeometry((x1-x0)*MM, (y1-y0)*MM, depth*MM), material)
      mesh.name = name
      mesh.position.set((x0+x1)*MM/2,(y0+y1)*MM/2,0)
      group.add(mesh)
    }
    const wallBox = (a: number, b: number, lo: number, hi: number) => {
      const before = wallGroup.children.length
      box(wallGroup, mat, a, b, lo, hi, wall.thickness, 'wall-solid')
      stats.wallMeshes += wallGroup.children.length-before
    }
    let cursor = 0
    for (const o of [...(wall.openings ?? [])].sort((a,b)=>a.from-b.from)) {
      if (!Number.isFinite(o.from) || !Number.isFinite(o.to)) continue
      const from = Math.max(cursor, Math.min(length,o.from)), to = Math.min(length,o.to)
      if (to<=from) continue
      const sill = Math.max(0, Math.min(height,o.sill ?? (o.type==='window'?900:0)))
      const head = Math.min(height,o.head ?? (o.type==='window'?2400:2100))
      if (head<=sill) continue
      wallBox(cursor,from,0,height); wallBox(from,to,0,sill); wallBox(from,to,head,height)
      cursor=to
      if (o.type==='hole') continue
      // Generic components use detected opening dimensions. Frame dimensions and
      // leaf/glazing details are provisional; no invented swing direction.
      const f=Math.min(55,(to-from)/5,(head-sill)/5), d=Math.min(wall.thickness,110)
      const g=new THREE.Group()
      g.name=o.type==='window'?'window-component':'door-component'
      g.userData.openingId=o.id ?? null
      openingGroup.add(g)
      box(g,frame,from,from+f,sill,head,d,'frame-left')
      box(g,frame,to-f,to,sill,head,d,'frame-right')
      box(g,frame,from+f,to-f,head-f,head,d,'frame-top')
      if (o.type==='window') {
        box(g,frame,from+f,to-f,sill,sill+f,d,'frame-bottom')
        box(g,glass,from+f,to-f,sill+f,head-f,10,'glass-pane')
        stats.windows++
      } else {
        box(g,leaf,from+f,to-f,sill+5,head-f,Math.min(45,d),'door-leaf')
        stats.doors++
      }
    }
    wallBox(cursor,length,0,height)
  }
  spec.walls.forEach(wallParts)

  function path<T extends THREE.Path>(target: T, points: Point[]): T {
    points.forEach(([x,z],i)=>i===0?target.moveTo(x*MM,-z*MM):target.lineTo(x*MM,-z*MM))
    target.closePath()
    return target
  }
  for (const region of preview.regions) {
    if (region.outline.length<3) continue
    const shape=path(new THREE.Shape(),region.outline)
    shape.holes=region.holes.filter(h=>h.length>=3).map(h=>path(new THREE.Path(),h))
    const geometry=new THREE.ExtrudeGeometry(shape,{depth:0.08,bevelEnabled:false})
    geometry.rotateX(-Math.PI/2)
    const mesh=new THREE.Mesh(geometry,floor)
    mesh.position.y=-0.08
    mesh.name='floor-region'; mesh.userData.regionId=region.id
    floors.add(mesh); stats.floors++
  }

  function setMode(mode: DisplayMode, opacity: number) {
    const alpha=mode==='transparent'?THREE.MathUtils.clamp(opacity,0,1):1
    exterior.opacity=alpha
    exterior.transparent=alpha<1
    exterior.depthWrite=alpha>=1
    exterior.side=alpha<1?THREE.DoubleSide:THREE.FrontSide
    exterior.needsUpdate=true
  }
  function dispose() {
    root.traverse(o=>{if(o instanceof THREE.Mesh)o.geometry.dispose()})
    for (const m of [exterior,interior,frame,leaf,glass,floor]) m.dispose()
  }
  return {root,stats,setMode,dispose}
}
