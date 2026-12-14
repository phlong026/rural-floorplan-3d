import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { HouseSpec } from './houseSpec'
import type { PreviewGeometry } from './previewGeometry'
import { buildFloorplanModel } from './modelGeometry'
import type { DisplayMode } from './modelGeometry'

export class FloorplanViewer {
  private renderer: THREE.WebGLRenderer
  private scene = new THREE.Scene()
  private camera = new THREE.PerspectiveCamera(42,1,0.01,200)
  private controls: OrbitControls
  private model: ReturnType<typeof buildFloorplanModel>
  private resizeObserver: ResizeObserver
  private labels = new THREE.Group()
  private center = new THREE.Vector3()
  private radius = 1
  private frame = 0
  private disposed = false
  private contextLost: (event: Event) => void

  constructor(private host: HTMLElement,spec: HouseSpec,preview: PreviewGeometry,
              mode: DisplayMode,opacity: number,onError: (message: string)=>void) {
    this.renderer=new THREE.WebGLRenderer({antialias:true,alpha:true})
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio,2))
    this.renderer.setClearColor(0x000000,0)
    this.renderer.outputColorSpace=THREE.SRGBColorSpace
    this.renderer.domElement.setAttribute('aria-label','可旋转的三维户型模型')
    this.contextLost=(event)=>{
      event.preventDefault()
      cancelAnimationFrame(this.frame)
      delete this.host.dataset.rendered
      onError('3D 渲染上下文已丢失，请重新生成或刷新页面。')
    }
    this.renderer.domElement.addEventListener('webglcontextlost',this.contextLost)
    this.host.appendChild(this.renderer.domElement)
    this.controls=new OrbitControls(this.camera,this.renderer.domElement)
    this.controls.enableDamping=true
    this.controls.maxPolarAngle=Math.PI*0.49
    this.scene.add(new THREE.HemisphereLight(0xffffff,0x8493a2,2.1))
    const sun=new THREE.DirectionalLight(0xffffff,2.2)
    sun.position.set(-7,12,8); this.scene.add(sun)
    this.model=buildFloorplanModel(spec,preview)
    this.scene.add(this.model.root,this.labels)
    const bounds=new THREE.Box3().setFromObject(this.model.root)
    if(!bounds.isEmpty()){
      const sphere=bounds.getBoundingSphere(new THREE.Sphere())
      this.center.copy(sphere.center); this.radius=Math.max(0.5,sphere.radius)
    }
    const markers=preview.regions.length?preview.regions.map(r=>({name:r.label,at:r.at})):spec.rooms
    for(const marker of markers){
      const canvas=document.createElement('canvas')
      canvas.width=512;canvas.height=128
      const ctx=canvas.getContext('2d')
      if(!ctx)continue
      ctx.fillStyle='rgba(24,42,56,0.84)';ctx.fillRect(4,4,504,120)
      ctx.fillStyle='#fff';ctx.font='bold 44px sans-serif'
      ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(marker.name,256,64,480)
      const texture=new THREE.CanvasTexture(canvas)
      texture.colorSpace=THREE.SRGBColorSpace
      const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:texture,depthTest:false}))
      sprite.position.set(marker.at[0]/1000,0.12,marker.at[1]/1000);sprite.scale.set(1.15,0.29,1)
      this.labels.add(sprite)
    }
    this.host.dataset.wallMeshes=String(this.model.stats.wallMeshes)
    this.host.dataset.doors=String(this.model.stats.doors)
    this.host.dataset.windows=String(this.model.stats.windows)
    this.host.dataset.floorMeshes=String(this.model.stats.floors)
    this.setDisplay(mode,opacity)
    this.resizeObserver=new ResizeObserver(()=>this.resize())
    this.resizeObserver.observe(host);this.resize();this.resetCamera();this.animate()
  }
  setDisplay(mode: DisplayMode,opacity: number) {
    this.model.setMode(mode,opacity)
    this.host.dataset.exteriorOpacity=String(mode==='white'?1:opacity)
  }
  resetCamera() {
    const vertical=THREE.MathUtils.degToRad(this.camera.fov/2)
    const horizontal=Math.atan(Math.tan(vertical)*this.camera.aspect)
    const distance=this.radius/Math.sin(Math.min(vertical,horizontal))*1.12
    this.camera.near=Math.max(0.01,this.radius/1000)
    this.camera.far=Math.max(200,distance*12);this.camera.updateProjectionMatrix()
    this.controls.target.copy(this.center)
    this.camera.position.copy(this.center).addScaledVector(new THREE.Vector3(0.8,1.3,1).normalize(),distance)
    this.controls.minDistance=Math.max(0.2,this.radius/12)
    this.controls.maxDistance=Math.max(distance*4,this.radius*8)
    this.controls.update()
  }
  private resize() {
    const width=Math.max(1,this.host.clientWidth),height=Math.max(1,this.host.clientHeight)
    this.renderer.setSize(width,height,false)
    this.camera.aspect=width/height;this.camera.updateProjectionMatrix()
  }
  private animate=()=>{
    if(this.disposed)return
    this.controls.update();this.renderer.render(this.scene,this.camera)
    this.host.dataset.rendered='true'
    this.frame=requestAnimationFrame(this.animate)
  }
  dispose(){
    this.disposed=true;cancelAnimationFrame(this.frame);this.resizeObserver.disconnect()
    this.controls.dispose();this.model.dispose()
    this.labels.traverse(o=>{if(o instanceof THREE.Sprite){o.material.map?.dispose();o.material.dispose()}})
    this.renderer.domElement.removeEventListener('webglcontextlost',this.contextLost)
    this.renderer.dispose();this.renderer.domElement.remove()
    for(const key of ['wallMeshes','doors','windows','floorMeshes','exteriorOpacity','rendered'])delete this.host.dataset[key]
  }
}
