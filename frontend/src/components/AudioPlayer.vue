<script setup>
import { computed, inject, ref, watch } from 'vue'
import { AudioLines, Pause, Play, SkipBack, SkipForward } from 'lucide-vue-next'
import { audioPlaybackKey, timeLabel } from '../lib/audio'

const {
  current, labels, time, duration, playing, playError, nextTrack, prevTrack,
  subtitleFile, cues, subtitleError, loadingSubtitles, selectSubtitle, toggle, advance, seek,
} = inject(audioPlaybackKey)
const scrollBox = ref(null)
const preview = ref(-1)
let pointer = null
let suppressClick = false
const active = computed(() => cues.value.findLastIndex((cue) => cue.start <= time.value && cue.end > time.value))
const selected = computed(() => preview.value >= 0 ? preview.value : active.value)

function centerCue() {
  const box = scrollBox.value
  const row = box?.children[active.value]
  if (row && !pointer) box.scrollTop = row.offsetTop + (row.offsetHeight - box.clientHeight) / 2
}
watch([active, scrollBox, cues], centerCue, { flush: 'post' })
function startDrag(event) {
  if (!event.isPrimary || event.button !== 0 || !duration.value) return
  suppressClick = false
  pointer = { id: event.pointerId, y: event.clientY, top: scrollBox.value.scrollTop, moved: false }
}
function moveDrag(event) {
  if (pointer?.id !== event.pointerId) return
  const delta = event.clientY - pointer.y
  if (!pointer.moved && Math.abs(delta) < 6) return
  const box = scrollBox.value
  if (!pointer.moved) box.setPointerCapture(pointer.id)
  pointer.moved = true
  box.scrollTop = pointer.top - delta
  const middle = box.scrollTop + box.clientHeight / 2
  let lo = 0
  let hi = box.children.length - 1
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2)
    const row = box.children[mid]
    if (row.offsetTop + row.offsetHeight < middle) lo = mid + 1
    else hi = mid
  }
  preview.value = lo
}
function finishDrag(event) {
  if (pointer?.id !== event.pointerId) return
  const cue = cues.value[preview.value]
  suppressClick = pointer.moved
  resetDrag()
  if (event.type === 'pointerup' && cue) seek(cue.start)
  centerCue()
}
function resetDrag() {
  const id = pointer?.id
  pointer = null
  preview.value = -1
  if (id !== undefined && scrollBox.value?.hasPointerCapture(id)) scrollBox.value.releasePointerCapture(id)
}
function selectCue(event, cue) {
  if (event.detail === 0 || !suppressClick) seek(cue.start)
  suppressClick = false
}
watch([current, subtitleFile], resetDrag)
</script>

<template>
  <section class="asmr-player" aria-label="音频播放器">
    <div class="asmr-now">
      <AudioLines :size="23" aria-hidden="true" />
      <div><small>{{ current.folder.title }}</small><strong>{{ current.track.title }}</strong></div>
      <label v-if="current.track.subtitles.length">{{ labels.lyrics }}
        <select :value="subtitleFile" :aria-label="labels.lyrics" @change="selectSubtitle($event.target.value)">
          <option value="">关闭</option>
          <option v-for="sub in current.track.subtitles" :key="sub.file" :value="sub.file">{{ sub.name }}</option>
        </select>
      </label>
    </div>
    <p v-if="playError" role="alert" class="asmr-error">{{ playError }}</p>
    <div class="asmr-transport">
      <button type="button" aria-label="上一轨" :disabled="!prevTrack" @click="advance(prevTrack)"><SkipBack :size="17" /></button>
      <button type="button" class="asmr-play" :aria-label="playing ? '暂停' : '播放'" @click="toggle">
        <Pause v-if="playing" :size="19" /><Play v-else :size="19" />
      </button>
      <button type="button" aria-label="下一轨" :disabled="!nextTrack" @click="advance(nextTrack)"><SkipForward :size="17" /></button>
      <span>{{ timeLabel(time) }}</span>
      <input aria-label="播放进度" type="range" min="0" :max="duration" step="0.1" :value="time"
        :disabled="!duration" @input="seek(Number($event.target.value))" />
      <span>{{ timeLabel(duration) }}</span>
    </div>
    <div v-if="subtitleFile" class="asmr-transcript">
      <p v-if="loadingSubtitles" class="state" role="status">正在载入{{ labels.lyrics }}…</p>
      <p v-else-if="subtitleError" class="state" role="status">{{ subtitleError }}</p>
      <template v-else>
        <div class="asmr-transcript-head">
          <small>点击{{ labels.lyrics }}或上下拖动定位</small>
          <output v-if="preview >= 0">{{ timeLabel(cues[preview]?.start) }}</output>
        </div>
        <div ref="scrollBox" class="asmr-cues" :class="{ dragging: preview >= 0 }"
          @pointerdown="startDrag" @pointermove="moveDrag" @pointerup="finishDrag"
          @pointercancel="finishDrag" @lostpointercapture.self="finishDrag" @pointerleave="pointer && !pointer.moved && resetDrag()">
          <button v-for="(cue, i) in cues" :key="i" type="button" :class="{ current: i === selected }"
            :aria-current="i === active ? 'true' : undefined" @click="selectCue($event, cue)">
            <time>{{ timeLabel(cue.start) }}</time><span>{{ cue.text }}</span>
          </button>
        </div>
      </template>
    </div>
  </section>
</template>
