<script setup>
import { inject, onUnmounted, ref, watch } from 'vue'
import { AudioLines, Pause, Play } from 'lucide-vue-next'
import { audioPlaybackKey } from '../lib/audio'

const { playing, toggle } = inject(audioPlaybackKey)
const active = ref(false)
const failed = ref(false)
let context

// Slowly vary the cutoff of two bands of filtered noise to suggest overlapping waves.
function surf(ctx, hz, seconds, level) {
  const noise = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate)
  const samples = noise.getChannelData(0)
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1
  const source = ctx.createBufferSource()
  source.buffer = noise
  source.loop = true
  const filter = ctx.createBiquadFilter()
  filter.frequency.value = hz
  const swell = ctx.createOscillator()
  swell.frequency.value = 1 / seconds
  const depth = ctx.createGain()
  depth.gain.value = hz * 0.78
  swell.connect(depth).connect(filter.frequency)
  const volume = ctx.createGain()
  volume.gain.value = 0
  volume.gain.setTargetAtTime(level, ctx.currentTime, 0.5)
  source.connect(filter).connect(volume).connect(ctx.destination)
  swell.start()
  source.start()
}

function stop() {
  context?.close()
  context = null
  active.value = false
}
async function listen() {
  if (context) return stop()
  try {
    context = new AudioContext()
    if (playing.value) toggle()
    surf(context, 360, 8, 0.28)
    surf(context, 1500, 6.3, 0.065)
    await context.resume()
    active.value = Boolean(context)
  } catch {
    stop()
    failed.value = true
  }
}
watch(playing, value => { if (value) stop() })
onUnmounted(stop)
</script>

<template>
  <button class="sea-sound" :disabled="failed" :aria-pressed="active" @click="listen">
    <AudioLines :size="18" />
    {{ failed ? '无法播放' : '海浪声' }}
    <Pause v-if="active" :size="12" fill="currentColor" />
    <Play v-else :size="12" fill="currentColor" />
  </button>
</template>
