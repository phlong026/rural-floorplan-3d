<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { demoHouse } from './houseSpec'
import { FloorplanViewer } from './viewer'

const host = ref<HTMLDivElement | null>(null)
const mode = ref<'white' | 'transparent'>('transparent')
const viewer = ref<FloorplanViewer | null>(null)

onMounted(() => {
  if (host.value) viewer.value = new FloorplanViewer(host.value, demoHouse, mode.value)
})
watch(mode, (value) => viewer.value?.setMode(value))
onBeforeUnmount(() => viewer.value?.dispose())
</script>

<template>
  <main class="app-shell">
    <header class="topbar">
      <div>
        <p class="eyebrow">RURAL FLOORPLAN 3D · POC</p>
        <h1>乡墅户型 3D 预览</h1>
        <p class="subtitle">从标准户型数据生成可交互的三维空间模型</p>
      </div>
      <div class="status"><span></span> Three.js 实时渲染</div>
    </header>

    <section class="viewer-card">
      <div class="toolbar">
        <div class="model-title">
          <strong>{{ demoHouse.name }}</strong>
          <span>{{ demoHouse.walls.length }} 面墙 · {{ demoHouse.rooms.length }} 个空间 · 层高 {{ demoHouse.height }} mm</span>
        </div>
        <div class="actions">
          <button :class="{ active: mode === 'white' }" @click="mode = 'white'">白模</button>
          <button :class="{ active: mode === 'transparent' }" @click="mode = 'transparent'">透明外壳</button>
          <button class="reset" @click="viewer?.resetCamera()">重置视角</button>
        </div>
      </div>
      <div ref="host" class="canvas-host">
        <div class="hint">拖动旋转 · 滚轮缩放 · 右键平移</div>
      </div>
      <footer class="viewer-footer">
        <span>示例数据 · HouseSpec v1 · 单位 mm</span>
        <span>透明画布 · 自适应窗口</span>
      </footer>
    </section>

    <section class="info-grid">
      <article><span class="info-icon">01</span><div><b>标准化户型数据</b><p>墙体中心线、厚度、门窗洞口均使用毫米坐标。</p></div></article>
      <article><span class="info-icon">02</span><div><b>实时三维几何</b><p>切换白模与透明外壳，无需重新加载页面。</p></div></article>
      <article><span class="info-icon">03</span><div><b>下一步：上传识别</b><p>接入 OpenCV 识别服务，将真实图纸转换为 HouseSpec。</p></div></article>
    </section>
  </main>
</template>
