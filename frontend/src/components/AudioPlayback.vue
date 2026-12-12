<script setup>
import { computed, nextTick, onBeforeUnmount, provide, ref, shallowRef, watch } from 'vue'
import { audioLabels, audioPlaybackKey, extension, fileUrl, parseLrc } from '../lib/audio'
import { canView, viewer } from '../lib/session'
import FloatingAudioPlayer from './FloatingAudioPlayer.vue'

const inlinePlayer = shallowRef(null)
const audio = ref(null)
const subtitleNode = ref(null)
const current = shallowRef(null)
const subtitleFile = ref('')
const cues = shallowRef([])
const time = ref(0)
const duration = ref(0)
const playing = ref(false)
const playError = ref('')
const subtitleError = ref('')
const loadingSubtitles = ref(false)
let preferredSubtitle = null

const labels = computed(() => audioLabels[current.value?.library])
const vtt = computed(() => extension(subtitleFile.value) === 'vtt')
const index = computed(() => current.value?.folder.tracks.findIndex((item) => item.id === current.value.track.id) ?? -1)
const nextTrack = computed(() => current.value?.folder.tracks[index.value + 1])
const prevTrack = computed(() => current.value?.folder.tracks[index.value - 1])

function isCurrentWork(library, id) {
  return current.value?.library === library && current.value.work.id === id
}
function sourceUrl(file) {
  return fileUrl(current.value.library, current.value.work.id, file)
}
function play() {
  const selection = current.value
  playError.value = ''
  audio.value.play().catch((error) => {
    if (current.value === selection && error.name !== 'AbortError') {
      playError.value = '无法播放这条音轨，请重试或检查文件格式。'
    }
  })
}
function toggle() {
  if (audio.value.paused) play()
  else audio.value.pause()
}
function load(library, work, folder, track, autoplay = true) {
  if (!isCurrentWork(library, work.id)) {
    preferredSubtitle = null
  } else if (current.value.track.id === track.id && current.value.track.file === track.file) {
    if (autoplay) toggle()
    return
  }
  current.value = { library, work, folder, track }
  subtitleFile.value = preferredSubtitle === '' ? ''
    : (track.subtitles.find((sub) => sub.name === preferredSubtitle) ?? track.subtitles[0])?.file || ''
  time.value = duration.value = 0
  playError.value = ''
  audio.value.src = sourceUrl(track.file)
  if (autoplay) play()
}
function advance(track, autoplay = !audio.value.paused) {
  if (!track || !current.value) return
  const { library, work, folder } = current.value
  load(library, work, folder, track, autoplay)
}
function sync() {
  time.value = audio.value.currentTime
  duration.value = Number.isFinite(audio.value.duration) ? audio.value.duration : 0
}
function seek(value) {
  if (!duration.value) return
  audio.value.currentTime = Math.min(duration.value, Math.max(0, value))
  sync()
}
function stop() {
  current.value = null
  subtitleFile.value = ''
  playing.value = false
  audio.value.pause()
  audio.value.removeAttribute('src')
  audio.value.load()
}

function selectSubtitle(file) {
  subtitleFile.value = file
  preferredSubtitle = current.value.track.subtitles.find((sub) => sub.file === file)?.name || ''
}
watch([current, subtitleFile], async ([, file], _, cleanup) => {
  const controller = new AbortController()
  cleanup(() => controller.abort())
  cues.value = []
  subtitleError.value = ''
  loadingSubtitles.value = Boolean(file)
  if (!file) return
  if (vtt.value) {
    await nextTick()
    if (!controller.signal.aborted && subtitleNode.value) subtitleNode.value.track.mode = 'hidden'
    return
  }
  try {
    const response = await fetch(sourceUrl(file), { signal: controller.signal })
    if (!response.ok) throw new Error()
    const parsed = parseLrc(await response.text())
    if (!controller.signal.aborted) setCues(parsed)
  } catch {
    if (!controller.signal.aborted) failSubtitles()
  }
})
function setCues(items) {
  cues.value = items
  loadingSubtitles.value = false
  if (!items.length) subtitleError.value = labels.value.lyrics + '文件里没有可显示的时间行。'
}
function loadVtt(event) {
  if (event.target !== subtitleNode.value) return
  setCues(Array.from(event.target.track.cues ?? [], (cue) => ({
    start: cue.startTime, end: cue.endTime, text: cue.getCueAsHTML().textContent,
  })))
}
function failSubtitles() {
  loadingSubtitles.value = false
  subtitleError.value = '无法读取' + labels.value.lyrics + '。'
}

watch(viewer, (user, previous) => {
  if (current.value && (user?.username !== previous?.username || !canView(current.value.library + '.view'))) stop()
})
onBeforeUnmount(stop)
provide(audioPlaybackKey, {
  current, labels, time, duration, playing, playError, nextTrack, prevTrack,
  subtitleFile, cues, subtitleError, loadingSubtitles, selectSubtitle,
  inlinePlayer, isCurrentWork, load, toggle, advance, seek, stop,
})
</script>

<template>
  <audio ref="audio" preload="metadata" @loadedmetadata="sync" @durationchange="sync" @timeupdate="sync"
    @play="playing = true" @pause="playing = false" @ended="advance(nextTrack, true)"
    @error="current && (playError = '无法读取这条音轨，请检查权限或重新选择。')">
    <track v-if="current && vtt" :key="current.track.id + ':' + sourceUrl(subtitleFile)" ref="subtitleNode"
      kind="metadata" :src="sourceUrl(subtitleFile)" @load="loadVtt" @error="$event.target === subtitleNode && failSubtitles()" />
  </audio>
  <slot />
  <FloatingAudioPlayer v-if="current && !inlinePlayer" />
</template>
