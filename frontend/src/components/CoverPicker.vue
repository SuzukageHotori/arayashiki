<script setup>
import { computed, onUnmounted, ref, shallowRef, watch, watchPostEffect } from 'vue'
import { ElButton } from 'element-plus'

defineProps({ cover: { type: String, required: true } })
const selected = defineModel({ type: Blob })

// Match the journal cards' 3:2 aspect ratio.
const width = 1176
const height = 784
const ratio = width / height
const sourceLimit = 25 * 1024 * 1024
const uploadLimit = 1024 * 1024
const fileInput = ref(null)
const dialog = ref(null)
const canvas = ref(null)
const image = shallowRef(null)
const preview = ref('')
const zoom = ref(1)
const position = ref({ x: 0.5, y: 0.5 })
const exporting = ref(false)
const error = ref('')
const cropError = ref('')
let sourceUrl = ''
let drag = null

watch(selected, (blob, _, onCleanup) => {
  preview.value = blob ? URL.createObjectURL(blob) : ''
  const url = preview.value
  if (url) onCleanup(() => URL.revokeObjectURL(url))
}, { immediate: true })

const crop = computed(() => {
  if (!image.value) return null
  const { naturalWidth, naturalHeight } = image.value
  const cropWidth = Math.min(naturalWidth, naturalHeight * ratio) / zoom.value
  const cropHeight = cropWidth / ratio
  const travelX = Math.max(0, naturalWidth - cropWidth)
  const travelY = Math.max(0, naturalHeight - cropHeight)
  return { cropWidth, cropHeight, travelX, travelY }
})

watchPostEffect(() => {
  if (!crop.value || !canvas.value) return
  const { cropWidth, cropHeight, travelX, travelY } = crop.value
  const ctx = canvas.value.getContext('2d', { alpha: false })
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, width, height)
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(image.value, position.value.x * travelX, position.value.y * travelY,
    cropWidth, cropHeight, 0, 0, width, height)
})

function clearSource() {
  if (sourceUrl) URL.revokeObjectURL(sourceUrl)
  sourceUrl = ''
  image.value = null
  drag = null
  exporting.value = false
}

onUnmounted(clearSource)

function closeCrop() {
  dialog.value.close()
  clearSource()
}

async function chooseFile(event) {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file) return
  error.value = ''
  if (file.size > sourceLimit) {
    error.value = '请选择不超过 25 MB 的图片'
    return
  }

  const url = URL.createObjectURL(file)
  sourceUrl = url
  zoom.value = 1
  position.value = { x: 0.5, y: 0.5 }
  cropError.value = ''
  dialog.value.showModal()
  const photo = new Image()
  photo.src = url
  try {
    await photo.decode()
    if (sourceUrl === url) image.value = photo
  } catch {
    if (sourceUrl !== url) return
    closeCrop()
    error.value = '无法读取图片，请尝试选择 JPG、PNG 或 WebP 文件'
  }
}

const clamp = (value) => Math.min(1, Math.max(0, value))

function pan(x, y) {
  const { cropWidth, cropHeight, travelX, travelY } = crop.value
  position.value = {
    x: travelX ? clamp(position.value.x + x * cropWidth / travelX) : position.value.x,
    y: travelY ? clamp(position.value.y + y * cropHeight / travelY) : position.value.y,
  }
}

function startDrag(event) {
  if (event.button !== 0 || drag || exporting.value) return
  event.currentTarget.setPointerCapture(event.pointerId)
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY }
}

function moveDrag(event) {
  if (drag?.id !== event.pointerId || exporting.value) return
  const rect = event.currentTarget.getBoundingClientRect()
  pan((drag.x - event.clientX) / rect.width, (drag.y - event.clientY) / rect.height)
  drag.x = event.clientX
  drag.y = event.clientY
}

function stopDrag(event) {
  if (drag?.id === event.pointerId) drag = null
}

function moveWithKeys(event) {
  const direction = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }
  const move = direction[event.key]
  if (!move || exporting.value) return
  event.preventDefault()
  pan(move[0] * 0.04, move[1] * 0.04)
}

async function applyCrop() {
  if (!image.value || exporting.value) return
  const source = image.value
  exporting.value = true
  cropError.value = ''
  try {
    const blob = await new Promise((resolve) => canvas.value.toBlob(resolve, 'image/jpeg', 0.9))
    if (image.value !== source) return
    if (!blob || blob.size > uploadLimit) throw new Error('无法生成封面，请尝试更换图片')
    selected.value = blob
    closeCrop()
  } catch {
    if (image.value !== source) return
    cropError.value = '无法生成封面，请尝试更换图片'
    exporting.value = false
  }
}
</script>

<template>
  <fieldset class="cover-picker">
    <legend>封面</legend>
    <img class="cover-preview" :src="preview || cover" alt="文章封面预览" />
    <div class="cover-actions">
      <input ref="fileInput" type="file" accept="image/*" hidden @change="chooseFile" />
      <ElButton @click="fileInput.click()">上传图片</ElButton>
      <ElButton v-if="selected" @click="selected = null">撤销更换</ElButton>
    </div>
    <p v-if="error" class="cover-error" role="alert">{{ error }}</p>

    <dialog
      ref="dialog"
      class="crop-dialog"
      aria-labelledby="cover-crop-title"
      @cancel.prevent="closeCrop"
    >
      <h2 id="cover-crop-title">裁切封面</h2>
      <p id="cover-crop-help">拖动图片或按方向键调整位置，滑动缩放滑块调整范围。</p>
      <canvas
        v-if="image"
        ref="canvas"
        :width="width"
        :height="height"
        tabindex="0"
        aria-label="裁切预览"
        aria-describedby="cover-crop-help"
        @pointerdown="startDrag"
        @pointermove="moveDrag"
        @lostpointercapture="stopDrag"
        @keydown="moveWithKeys"
      ></canvas>
      <p v-else class="crop-loading" role="status">正在读取图片…</p>
      <label class="crop-zoom">
        缩放
        <input v-model.number="zoom" type="range" min="1" max="4" step="0.01" :disabled="!image || exporting" />
      </label>
      <p v-if="cropError" class="cover-error" role="alert">{{ cropError }}</p>
      <div class="cover-actions crop-actions">
        <ElButton @click="closeCrop">取消</ElButton>
        <ElButton type="primary" :disabled="!image" :loading="exporting" @click="applyCrop">
          使用裁切结果
        </ElButton>
      </div>
    </dialog>
  </fieldset>
</template>

<style scoped>
.cover-picker legend {
  color: var(--text);
  font-size: 14px;
  margin-bottom: 8px;
}
.cover-preview {
  display: block;
  width: min(100%, 320px);
  aspect-ratio: var(--article-cover-ratio);
  object-fit: cover;
  border-radius: 8px;
  background: var(--soft);
}
.cover-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.cover-actions :deep(.el-button + .el-button) {
  margin-left: 0;
}
.crop-dialog {
  width: min(620px, calc(100% - 24px));
  max-height: calc(100% - 24px);
  padding: clamp(14px, 4vw, 24px);
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--panel);
  color: inherit;
}
.crop-dialog::backdrop {
  background: #051c2a99;
}
.crop-dialog h2 {
  margin: 0;
  font: 600 22px var(--serif);
}
.crop-dialog p {
  font-size: 14px;
  color: var(--muted);
  margin: 8px 0 14px;
}
.crop-dialog canvas,
.crop-loading {
  display: block;
  width: 100%;
  aspect-ratio: var(--article-cover-ratio);
  border-radius: 8px;
  background: var(--soft);
}
.crop-dialog canvas {
  height: auto;
  cursor: grab;
  touch-action: none;
}
.crop-dialog canvas:active {
  cursor: grabbing;
}
.crop-loading {
  display: grid;
  place-items: center;
}
.crop-dialog .crop-zoom {
  display: flex;
  align-items: center;
  margin-top: 12px;
  white-space: nowrap;
}
.crop-zoom input[type='range'] {
  padding: 0;
  border: 0;
  accent-color: var(--accent);
}
.cover-error,
.crop-dialog .cover-error {
  color: var(--danger);
  font-size: 14px;
}
.crop-actions {
  justify-content: flex-end;
}
</style>
