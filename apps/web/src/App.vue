<script setup lang="ts">
import { onBeforeUnmount, ref, watch, shallowRef } from 'vue'
import { FloorplanViewer } from './viewer'
import type { DisplayMode } from './modelGeometry'
import type { RecognitionResult } from './previewGeometry'

const host=ref<HTMLDivElement|null>(null)
const result=shallowRef<RecognitionResult|null>(null)
const selected=shallowRef<File|null>(null)
const widthMm=ref<number|string>('')
const mode=ref<DisplayMode>('transparent')
const opacity=ref(28)
const busy=ref(false)
const error=ref('')
let viewer: FloorplanViewer|null=null
let request: AbortController|null=null

function selectFile(event: Event){
  const file=(event.target as HTMLInputElement).files?.[0]
  if(file){selected.value=file;void generate()}
}
async function generate(){
  if(!selected.value||!host.value)return
  const width=Number(widthMm.value)
  if(widthMm.value!==''&&(!Number.isFinite(width)||width<1000||width>100000)){
    error.value='已知宽度应为 1000–100000 mm。';return
  }
  request?.abort()
  const current=new AbortController();request=current
  busy.value=true;error.value=''
  viewer?.dispose();viewer=null;result.value=null
  try{
    const form=new FormData();form.append('file',selected.value)
    if(widthMm.value!=='')form.append('total_width_mm',String(width))
    else form.append('allow_estimated_scale','true')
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
onBeforeUnmount(()=>{request?.abort();viewer?.dispose()})
</script>

<template>
  <main class="app-shell">
    <header class="topbar">
      <div><p class="eyebrow">RURAL FLOORPLAN 3D</p><h1>户型图转 3D</h1>
      <p class="subtitle">上传平面图，自动生成可旋转的透明穿透模型。</p></div>
    </header>
    <section class="viewer-card">
      <div class="toolbar upload-controls">
        <label>上传户型图 <input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf,.dxf" @change="selectFile" /></label>
        <label>已知总宽（选填，mm） <input v-model="widthMm" type="number" min="1000" max="100000" placeholder="无尺寸时生成比例预览" /></label>
        <div class="actions"><button :disabled="!selected||busy" @click="generate">重新生成</button></div>
      </div>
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
      <div ref="host" class="canvas-host" data-testid="viewport">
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
