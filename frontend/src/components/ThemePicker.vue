<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElDropdown, ElDropdownItem, ElDropdownMenu } from 'element-plus'
import 'element-plus/es/components/dropdown/style/css'
import { Check, Moon, Sun, SunMoon } from 'lucide-vue-next'
import { getTimes } from 'suncalc'

const modes = {
  day: { label: '日间', icon: Sun },
  night: { label: '夜间', icon: Moon },
  auto: { label: '自动', icon: SunMoon },
}
const root = document.documentElement
const mode = ref(root.dataset.theme)
const autoDetail = ref('跟随日出日落')
const title = computed(() => `切换主题，当前为${modes[mode.value].label}模式`)
const clock = new Intl.DateTimeFormat('zh-CN', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
const popperOptions = { modifiers: [{ name: 'preventOverflow', options: { padding: 10 } }] }
const hourMs = 60 * 60 * 1000
let coords
let timer
let requestId = 0

function updateTheme() {
  clearTimeout(timer)
  let night = mode.value === 'night'
  if (mode.value === 'auto') {
    const now = new Date()
    const { sunrise, sunset, alwaysDown } = coords
      ? getTimes(now, coords.latitude, coords.longitude)
      : { sunrise: new Date(now).setHours(6, 0, 0, 0), sunset: new Date(now).setHours(18, 0, 0, 0) }
    night = Boolean(alwaysDown || (sunrise && now < sunrise) || (sunset && now >= sunset))
    if (!coords) autoDetail.value = '固定 06:00–18:00'
    else if (sunrise && sunset) autoDetail.value = `日照 ${clock.format(sunrise)}–${clock.format(sunset)}`
    else autoDetail.value = night ? '太阳在地平线下' : '太阳在地平线上方'

    // 在下次日出或日落时切换，跨日和时区变化时也定期校准。
    const next = [sunrise, sunset].find(time => time > now)
    timer = setTimeout(updateTheme, next ? Math.min(next - now, hourMs) : hourMs)
  }
  root.classList.toggle('night', night)
  document.querySelector('meta[name="theme-color"]').content = night ? '#10242e' : '#fcfbf6'
}

function applyMode(value) {
  const id = ++requestId
  mode.value = value
  root.dataset.theme = value
  coords = null
  autoDetail.value = '跟随日出日落'
  updateTheme()
  if (value !== 'auto') return

  function located(position) {
    if (id !== requestId) return
    coords = position?.coords
    updateTheme()
  }
  try {
    if (!navigator.geolocation) return
    autoDetail.value = '正在定位…'
    navigator.geolocation.getCurrentPosition(located, () => located(), { timeout: 8000, maximumAge: hourMs })
  } catch {
    located()
  }
}

function selectMode(value) {
  try { localStorage.setItem('theme', value) } catch {}
  applyMode(value)
}

function resume() {
  if (!document.hidden && mode.value === 'auto') updateTheme()
}
onMounted(() => {
  applyMode(mode.value)
  document.addEventListener('visibilitychange', resume)
})
onUnmounted(() => {
  requestId++
  clearTimeout(timer)
  document.removeEventListener('visibilitychange', resume)
})
</script>

<template>
  <ElDropdown trigger="click" placement="top" popper-class="theme-menu" :popper-options="popperOptions" @command="selectMode">
    <button class="icon-btn" :aria-label="title" :title="title">
      <component :is="modes[mode].icon" :size="20" />
    </button>
    <template #dropdown>
      <ElDropdownMenu>
        <ElDropdownItem v-for="(item, key) in modes" :key="key" :command="key" :aria-current="mode === key">
          <component :is="item.icon" :size="17" />
          <span>{{ item.label }}<small v-if="key === 'auto'">{{ autoDetail }}</small></span>
          <Check v-if="mode === key" :size="16" />
        </ElDropdownItem>
      </ElDropdownMenu>
    </template>
  </ElDropdown>
</template>

<style>
.theme-menu.el-popper {
  min-width: 188px;
  border-radius: 10px;
  transition-duration: .08s;
  --el-border-color-light: var(--line);
  --el-dropdown-menuItem-hover-fill: var(--soft);
  --el-dropdown-menuItem-hover-color: var(--accent);
}
.theme-menu .el-dropdown-menu { background: transparent; }
.theme-menu .el-dropdown-menu__item { gap: 10px; padding: 9px 14px; }
.theme-menu .el-dropdown-menu__item[aria-current="true"] { color: var(--accent); font-weight: 600; }
.theme-menu span { flex: 1; }
.theme-menu small { display: block; font-size: 12px; font-weight: 400; color: var(--muted); }
</style>
