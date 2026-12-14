<script setup lang="ts">
import { onBeforeUnmount, ref, watch, shallowRef, computed } from 'vue'
import { RATIOS, scaleFromPoints, scaleFromPrint } from './calibration'
import type { Point } from './calibration'
import { FloorplanViewer } from './viewer'
import type { DisplayMode } from './modelGeometry'
import type { RecognitionResult } from './previewGeometry'

const host=ref<HTMLDivElement|null>(null)
const result=shallowRef<RecognitionResult|null>(null)
const selected=shallowRef<File|null>(null)
const widthMm=ref<number|string>('')
const calibration=ref<'points'|'print'|'width'|'estimate'|'cad'>('points')
const imageUrl=ref('')
const pixels=ref<Point|null>(null)
const points=ref<Point[]>([])
const actualMm=ref<number|string>('')
const ratio=ref(100)
const dpi=ref<number|string>('')
const raster=computed(()=>!!selected.value && /\.(png|jpe?g|webp)$/i.test(selected.value.name))
const scale=computed(()=>{
  try {
    if(calibration.value==='points'&&points.value.length===2) return scaleFromPoints(points.value[0],points.value[1],Number(actualMm.value))
    if(calibration.value==='print')return scaleFromPrint(ratio.value,Number(dpi.value))
  }catch{}
  return null
})
const canGenerate=computed(()=>!!selected.value && !busy.value && (
  calibration.value==='estimate'||calibration.value==='cad'||
  (calibration.value==='width'&&Number(widthMm.value)>=1000&&Number(widthMm.value)<=100000)||
  ((calibration.value==='points'||calibration.value==='print')&&!!pixels.value&&scale.value!==null)
))
const mode=ref<DisplayMode>('transparent')
const opacity=ref(28)
const busy=ref(false)
const error=ref('')
let viewer: FloorplanViewer|null=null
let request: AbortController|null=null

async function selectFile(event: Event){
  const file=(event.target as HTMLInputElement).files?.[0]
  if(!file)return
  request?.abort();request=null;busy.value=false
  viewer?.dispose();viewer=null;result.value=null;error.value=''
  if(imageUrl.value)URL.revokeObjectURL(imageUrl.value)
  imageUrl.value='';pixels.value=null;points.value=[];actualMm.value='';dpi.value='';widthMm.value=''
  selected.value=file
  calibration.value=raster.value?'points':'cad'
  if(raster.value){
    try{
      const bitmap=await createImageBitmap(file)
      const dimensions: Point=[bitmap.width,bitmap.height];bitmap.close()
      if(selected.value!==file)return
      pixels.value=dimensions
      imageUrl.value=URL.createObjectURL(file)
    }catch{
      if(selected.value===file)error.value='无法读取这张图片，请重新选择。'
    }
  }
}
function selectPoint(event: MouseEvent){
  if(calibration.value!=='points'||!pixels.value)return
  const rect=(event.currentTarget as HTMLElement).getBoundingClientRect()
  const p:Point=[Math.max(0,Math.min(pixels.value[0],(event.clientX-rect.left)/rect.width*pixels.value[0])),Math.max(0,Math.min(pixels.value[1],(event.clientY-rect.top)/rect.height*pixels.value[1]))]
  points.value=points.value.length===2?[p]:[...points.value,p]
}
function returnToCalibration(){
  request?.abort();request=null;busy.value=false;error.value=''
  viewer?.dispose();viewer=null;result.value=null
}
async function generate(){
  if(!selected.value||!host.value||!canGenerate.value)return
  request?.abort()
  const current=new AbortController();request=current
  busy.value=true;error.value=''
  viewer?.dispose();viewer=null;result.value=null
  try{
    const form=new FormData();form.append('file',selected.value)
    if(calibration.value==='width')form.append('total_width_mm',String(widthMm.value))
    else if(calibration.value==='points'||calibration.value==='print')form.append('scale_mm_per_px',String(scale.value))
    else if(calibration.value==='estimate')form.append('allow_estimated_scale','true')
    const response=await fetch('/api/v1/recognitions',{method:'POST',body:form,signal:current.signal})
    const data=await response.json()
    if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:data.detail?.message??'识别失败，请检查图纸和尺寸。')
    const model=data as RecognitionResult
    if(current.signal.aborted)return
    if(!model.house_spec?.walls?.length||!model.preview_geometry)throw new Error('后端没有返回可用的户型预览数据。')
    mode.value='transparent'
    viewer=new FloorplanViewer(host.value!,model.house_spec,model.preview_geometry,mode.value,opacity.value/100,m=>error.value=m)
    result.value=model
  }catch(e){
    if(!current.signal.aborted){error.value=e instanceof Error?e.message:'生成失败，请重试。';viewer?.dispose();viewer=null}
  }finally{if(request===current)busy.value=false}
}
watch([mode,opacity],()=>viewer?.setDisplay(mode.value,opacity.value/100))
onBeforeUnmount(()=>{request?.abort();viewer?.dispose();if(imageUrl.value)URL.revokeObjectURL(imageUrl.value)})
</script>

<template>
  <main class="app-shell">
    <header class="topbar">
      <div><p class="eyebrow">RURAL FLOORPLAN 3D</p><h1>户型图转 3D</h1>
      <p class="subtitle">上传平面图，自动生成可旋转的透明穿透模型。</p></div>
    </header>
    <section class="viewer-card">
      <div class="toolbar upload-controls">
        <label>① 导入户型图 <input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf,.dxf" @change="selectFile" /></label>
        <div class="actions" v-if="result"><button @click="returnToCalibration">重新匹配尺寸</button></div>
      </div>
      <section v-if="selected&&!result&&!busy" class="calibration-panel">
        <div class="calibration-image">
          <div v-if="imageUrl&&pixels" class="plan-image" @click="selectPoint" data-testid="calibration-image">
            <img :src="imageUrl" alt="待匹配尺寸的户型平面图" draggable="false" />
            <svg :viewBox="'0 0 '+pixels[0]+' '+pixels[1]" preserveAspectRatio="none">
              <line v-if="points.length===2" :x1="points[0][0]" :y1="points[0][1]" :x2="points[1][0]" :y2="points[1][1]" stroke="#1673ee" stroke-width="3" vector-effect="non-scaling-stroke" />
              <circle v-for="(p,i) in points" :key="i" :cx="p[0]" :cy="p[1]" :r="Math.max(pixels[0],pixels[1])*0.004" fill="#1673ee" stroke="white" stroke-width="2" vector-effect="non-scaling-stroke"/>
            </svg>
          </div>
          <p v-else>已选择 {{selected.name}}</p>
        </div>
        <div class="calibration-options">
          <h2>② 匹配实际尺寸</h2>
          <p>三维模型统一按毫米生成，图纸比例只用于换算。</p>
          <label>尺寸匹配方式
            <select v-model="calibration">
              <option v-if="raster" value="points">已知尺寸线（推荐）</option>
              <option v-if="raster" value="print">图纸比例 + 原始 DPI</option>
              <option value="width">已知识别外轮廓总宽</option>
              <option value="estimate">快速比例预览（估算）</option>
              <option v-if="!raster" value="cad">CAD / 矢量 PDF 原图单位</option>
            </select>
          </label>
          <template v-if="calibration==='points'">
            <p>点击图纸上同一条尺寸线的两个端点，再输入图上标注的实际长度。</p>
            <div class="actions"><span>已选 {{points.length}} / 2 个端点</span><button @click="points=[]">重新选点</button></div>
            <label>实际长度（mm）<input v-model="actualMm" type="number" min="1" placeholder="如 12000" /></label>
          </template>
          <template v-else-if="calibration==='print'">
            <label>图纸比例<select v-model.number="ratio"><option v-for="r in RATIOS" :key="r" :value="r">1:{{r}}</option></select></label>
            <label>原始有效 DPI<input v-model="dpi" type="number" min="36" max="1200" placeholder="请输入可信原始 DPI" /></label>
            <p>截图、压缩或重新缩放的图片请改用已知尺寸线，不可直接套用纸面比例。</p>
          </template>
          <label v-else-if="calibration==='width'">总宽（mm）<input v-model="widthMm" type="number" min="1000" max="100000" placeholder="识别外轮廓实际总宽" /></label>
          <p v-else-if="calibration==='estimate'">尺寸未经校准，仅用于查看空间，不可用于报价或施工。</p>
          <p v-else>按 CAD 单位或矢量尺寸识别；未知比例须复核。</p>
          <strong v-if="scale!==null">换算：1 px = {{scale.toFixed(4)}} mm</strong>
          <button class="generate-button" :disabled="!canGenerate" @click="generate">③ 生成透明 3D</button>
        </div>
      </section>
      <div v-if="result" class="toolbar">
        <div class="model-title">
          <strong>{{result.house_spec.name}}</strong>
          <span>{{result.house_spec.walls.length}} 面墙 · {{result.preview_geometry.regions.length}} 个闭合空间 · 层高和洞口高度待核实</span>
        </div>
        <div class="actions">
          <button :class="{active:mode==='white'}" @click="mode='white'">白模</button>
          <button :class="{active:mode==='transparent'}" @click="mode='transparent'">透明穿透</button>
          <label class="opacity-control">外墙不透明度 {{opacity}}% <input v-model.number="opacity" type="range" min="0" max="100" :disabled="mode==='white'" aria-label="外墙不透明度" /></label>
          <button @click="viewer?.resetCamera()">重置视角</button>
        </div>
      </div>
      <div ref="host" v-show="busy||!!result||!selected||!!error" class="canvas-host" data-testid="viewport">
        <div v-if="busy" class="viewport-message">正在识别并生成 3D 模型…</div>
        <div v-else-if="error" class="viewport-message" role="alert">{{error}}</div>
        <div v-else-if="!result" class="viewport-message">选择一张户型平面图开始生成</div>
        <div v-else class="hint">拖动旋转 · 滚轮缩放 · 右键平移 · 默认无屋顶</div>
      </div>
      <footer v-if="result" class="viewer-footer">
        <span v-if="result.recognition.scale_status==='estimated_preview'">比例预览：未校准真实尺寸，不可用于报价或施工</span>
        <span v-else>识别初稿，尺寸与构件待核对</span>
        <a v-if="result.artifacts.overlay" :href="result.artifacts.overlay" target="_blank" rel="noopener">查看识别叠加图</a>
      </footer>
      <details v-if="result" class="review-notes">
        <summary>识别说明（{{result.warnings.length}} 项）</summary>
        <p v-for="(warning,index) in result.warnings" :key="index">{{warning}}</p>
      </details>
    </section>
  </main>
</template>
