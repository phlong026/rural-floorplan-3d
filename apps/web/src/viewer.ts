import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { HouseSpec, WallSpec } from './houseSpec'

type DisplayMode = 'white' | 'transparent'

const MM = 0.001

function wallMeshes(wall: WallSpec, defaultHeight: number, material: THREE.Material) {
  const dx = wall.b[0] - wall.a[0]
  const dz = wall.b[1] - wall.a[1]
  const length = Math.hypot(dx, dz)
  if (length <= 0) return []
  const angle = Math.atan2(dz, dx)
  const openings = [...(wall.openings ?? [])]
    .filter((o) => Number.isFinite(o.from) && Number.isFinite(o.to) && o.to > o.from)
    .map((o) => ({ ...o, from: Math.max(0, Math.min(length, o.from)), to: Math.max(0, Math.min(length, o.to)) }))
    .filter((o) => o.to > o.from)
    .sort((a, b) => a.from - b.from)

  const meshes: THREE.Mesh[] = []
  const addBox = (start: number, end: number, bottom: number, top: number) => {
    if (end - start < 1 || top - bottom < 1) return
    const geometry = new THREE.BoxGeometry((end - start) * MM, (top - bottom) * MM, wall.thickness * MM)
    const mesh = new THREE.Mesh(geometry, material)
    const mid = (start + end) / 2
    const x = (wall.a[0] + Math.cos(angle) * mid) * MM
    const z = (wall.a[1] + Math.sin(angle) * mid) * MM
    mesh.position.set(x, (bottom + top) * MM / 2, z)
    mesh.rotation.y = -angle
    mesh.castShadow = true
    mesh.receiveShadow = true
    meshes.push(mesh)
  }

  let cursor = 0
  for (const opening of openings) {
    const from = Math.max(cursor, opening.from)
    const to = Math.max(from, opening.to)
    const height = wall.height ?? defaultHeight
    const sill = opening.type === 'door' || opening.type === 'hole' ? 0 : Math.max(0, opening.sill ?? 900)
    const head = Math.min(height, Math.max(sill, opening.head ?? (opening.type === 'door' ? 2100 : 2400)))
    addBox(cursor, from, 0, height)
    addBox(from, to, 0, sill)
    addBox(from, to, head, height)
    cursor = Math.max(cursor, to)
  }
  addBox(cursor, length, 0, wall.height ?? defaultHeight)
  return meshes
}

export class FloorplanViewer {
  private renderer: THREE.WebGLRenderer
  private scene = new THREE.Scene()
  private camera: THREE.PerspectiveCamera
  private controls: OrbitControls
  private frame = 0
  private resizeObserver: ResizeObserver
  private wallMaterials: THREE.MeshStandardMaterial[] = []
  private disposed = false

  constructor(private host: HTMLElement, private spec: HouseSpec) {
    this.scene.background = null
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.setClearColor(0x000000, 0)
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.host.appendChild(this.renderer.domElement)

    this.camera = new THREE.PerspectiveCamera(42, 1, 0.01, 200)
    this.camera.position.set(10, 9, 12)
    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    this.controls.target.set(4.5, 1, 3.5)
    this.controls.minDistance = 2
    this.controls.maxDistance = 45
    this.controls.maxPolarAngle = Math.PI * 0.49

    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x687080, 2.1))
    const sun = new THREE.DirectionalLight(0xffffff, 2.2)
    sun.position.set(-7, 12, 8)
    sun.castShadow = true
    this.scene.add(sun)

    const grid = new THREE.GridHelper(30, 30, 0x9ca3af, 0xd1d5db)
    grid.position.y = -0.015
    this.scene.add(grid)

    this.buildModel('white')
    this.resizeObserver = new ResizeObserver(() => this.resize())
    this.resizeObserver.observe(host)
    this.resize()
    this.animate()
  }

  private buildModel(mode: DisplayMode) {
    this.wallMaterials.forEach((m) => m.dispose())
    this.wallMaterials = []
    const old = this.scene.getObjectByName('floorplan-model')
    if (old) {
      this.scene.remove(old)
      old.traverse((o) => {
        if (o instanceof THREE.Mesh) o.geometry.dispose()
      })
    }

    const root = new THREE.Group()
    root.name = 'floorplan-model'
    const wallMat = new THREE.MeshStandardMaterial({
      color: mode === 'white' ? 0xe8e9e7 : 0xddeeff,
      roughness: 0.82,
      transparent: mode === 'transparent',
      opacity: mode === 'transparent' ? 0.28 : 1,
      depthWrite: mode !== 'transparent',
      side: THREE.DoubleSide,
    })
    this.wallMaterials.push(wallMat)

    for (const wall of this.spec.walls) {
      for (const mesh of wallMeshes(wall, this.spec.height, wallMat)) root.add(mesh)
    }

    const width = Math.max(1, ...this.spec.walls.map((w) => Math.max(w.a[0], w.b[0]))) * MM
    const depth = Math.max(1, ...this.spec.walls.map((w) => Math.max(w.a[1], w.b[1]))) * MM
    const floor = new THREE.Mesh(
      new THREE.BoxGeometry(width + 0.5, 0.06, depth + 0.5),
      new THREE.MeshStandardMaterial({ color: 0xb9ad9b, roughness: 1 }),
    )
    floor.position.set(width / 2, -0.04, depth / 2)
    floor.receiveShadow = true
    root.add(floor)

    const roomMat = new THREE.MeshStandardMaterial({ color: 0x9ca3af, transparent: true, opacity: 0.12, side: THREE.DoubleSide })
    for (const room of this.spec.rooms) {
      const label = this.makeLabel(room.name)
      label.position.set(room.at[0] * MM, 0.04, room.at[1] * MM)
      root.add(label)
    }

    this.scene.add(root)
  }

  private makeLabel(value: string) {
    const canvas = document.createElement('canvas')
    canvas.width = 512
    canvas.height = 128
    const ctx = canvas.getContext('2d')!
    ctx.fillStyle = 'rgba(17,24,39,0.72)'
    ctx.roundRect(4, 4, 504, 120, 22)
    ctx.fill()
    ctx.fillStyle = '#ffffff'
    ctx.font = 'bold 48px sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(value, 256, 64)
    const texture = new THREE.CanvasTexture(canvas)
    texture.colorSpace = THREE.SRGBColorSpace
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, depthTest: false }))
    sprite.scale.set(1.15, 0.29, 1)
    return sprite
  }

  setMode(mode: DisplayMode) {
    this.buildModel(mode)
  }

  resetCamera() {
    this.camera.position.set(10, 9, 12)
    this.controls.target.set(4.5, 1, 3.5)
    this.controls.update()
  }

  private resize() {
    const width = Math.max(1, this.host.clientWidth)
    const height = Math.max(1, this.host.clientHeight)
    this.renderer.setSize(width, height, false)
    this.camera.aspect = width / height
    this.camera.updateProjectionMatrix()
  }

  private animate = () => {
    if (this.disposed) return
    this.frame = requestAnimationFrame(this.animate)
    this.controls.update()
    this.renderer.render(this.scene, this.camera)
  }

  dispose() {
    this.disposed = true
    cancelAnimationFrame(this.frame)
    this.resizeObserver.disconnect()
    this.controls.dispose()
    this.scene.traverse((o) => {
      if (o instanceof THREE.Mesh) o.geometry.dispose()
      if (o instanceof THREE.Sprite) o.material.map?.dispose()
    })
    this.wallMaterials.forEach((m) => m.dispose())
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }
}
