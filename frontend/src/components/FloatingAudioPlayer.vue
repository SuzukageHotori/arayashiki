<script setup>
import { computed, inject, onMounted, onUnmounted, ref } from 'vue'
import { GripHorizontal, X } from 'lucide-vue-next'
import AudioPlayer from './AudioPlayer.vue'
import { audioPlaybackKey } from '../lib/audio'

const { current, stop } = inject(audioPlaybackKey)
const workPath = computed(() => '/' + current.value.library + '/' + current.value.work.id)
const panel = ref(null)
const panelHeight = ref(0)
const position = ref(null)
const style = computed(() => position.value && {
  left: position.value.x + 'px', top: position.value.y + 'px', right: 'auto', bottom: 'auto',
})
let drag = null
let observer

function moveTo(x, y) {
  const { clientWidth, clientHeight } = document.documentElement
  const gap = 12
  position.value = {
    x: Math.max(gap, Math.min(x, clientWidth - panel.value.offsetWidth - gap)),
    y: Math.max(gap, Math.min(y, clientHeight - panel.value.offsetHeight - gap)),
  }
}
function keepInView() {
  if (position.value) moveTo(position.value.x, position.value.y)
}
function startDrag(event) {
  if (!event.isPrimary || event.button !== 0) return
  const box = panel.value.getBoundingClientRect()
  drag = { id: event.pointerId, x: event.clientX - box.left, y: event.clientY - box.top }
  event.currentTarget.setPointerCapture(event.pointerId)
}
function moveDrag(event) {
  if (drag?.id === event.pointerId) moveTo(event.clientX - drag.x, event.clientY - drag.y)
}
function moveByKey(event) {
  const step = { ArrowLeft: [-16, 0], ArrowRight: [16, 0], ArrowUp: [0, -16], ArrowDown: [0, 16] }[event.key]
  if (!step) return
  event.preventDefault()
  const box = panel.value.getBoundingClientRect()
  moveTo(box.left + step[0], box.top + step[1])
}
onMounted(() => {
  observer = new ResizeObserver(() => {
    panelHeight.value = panel.value.offsetHeight
    keepInView()
  })
  observer.observe(panel.value)
  window.addEventListener('resize', keepInView)
})
onUnmounted(() => {
  observer.disconnect()
  window.removeEventListener('resize', keepInView)
})
</script>

<template>
  <div class="audio-mini-space" aria-hidden="true" :style="{ height: panelHeight + 'px' }"></div>
  <aside ref="panel" class="audio-mini" :style="style" aria-label="浮动播放器">
    <div class="audio-mini-head">
      <button type="button" class="audio-mini-grip" title="拖动或用方向键移动小窗" aria-label="移动小窗"
        @pointerdown="startDrag" @pointermove="moveDrag" @lostpointercapture="drag = null" @keydown="moveByKey">
        <GripHorizontal :size="18" aria-hidden="true" />
      </button>
      <RouterLink :to="workPath" :title="'返回' + current.work.title">{{ current.work.title }}</RouterLink>
      <button type="button" title="停止并关闭" aria-label="停止并关闭播放器" @click="stop"><X :size="18" /></button>
    </div>
    <AudioPlayer />
  </aside>
</template>
