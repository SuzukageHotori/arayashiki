<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElDrawer } from 'element-plus'
import 'element-plus/es/components/drawer/style/css'
import { ArrowUp, Github, Menu, Search, UserRound } from 'lucide-vue-next'
import AudioPlayback from './components/AudioPlayback.vue'
import SiteNav from './components/SiteNav.vue'
import JournalSearch from './components/JournalSearch.vue'
import ThemePicker from './components/ThemePicker.vue'
import { canView, refreshViewer, viewer } from './lib/session'

const open = ref(false)
const desktop = window.matchMedia('(width > 960px)')
function closeDrawer() {
  open.value = false
}
const route = useRoute()
const router = useRouter()
const accountLink = computed(() => {
  if (viewer.value) return '/account'
  if (route.path === '/login') return route.fullPath
  return { path: '/login', query: { next: route.fullPath } }
})
const allowed = computed(() => canView(route.meta.permission))
watch(() => viewer.value?.must_change_password, (required) => {
  if (required && route.path !== '/account' && route.path !== '/login') router.replace('/account')
})
watch(allowed, (value) => {
  if (value) return
  if (viewer.value) router.replace('/')
  else router.replace({ path: '/login', query: route.path === '/account' ? {} : { next: route.fullPath } })
})
function recheck() {
  if (!document.hidden) refreshViewer().catch(() => {})
}
onMounted(() => {
  desktop.addEventListener('change', closeDrawer)
  window.addEventListener('focus', recheck)
  document.addEventListener('visibilitychange', recheck)
})
onUnmounted(() => {
  desktop.removeEventListener('change', closeDrawer)
  window.removeEventListener('focus', recheck)
  document.removeEventListener('visibilitychange', recheck)
})
watch(() => route.fullPath, closeDrawer)
const searching = ref(false)
function backToTop() {
  document.getElementById('top').focus({ preventScroll: true })
  window.scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
}
</script>

<template>
  <a class="skip-link" href="#main">跳至正文</a>
  <header id="top" class="masthead" tabindex="-1">
    <div class="wrap masthead-inner">
      <button class="icon-btn mobile-toggle" aria-label="打开导航" :aria-expanded="open" @click="open = true">
        <Menu />
      </button>
      <RouterLink class="brand" to="/" aria-label="Arayashiki 首页">
        <img src="/mark.svg" width="47" height="44" alt="" />
        海风手记
      </RouterLink>
      <SiteNav />
      <div class="header-actions">
        <button class="icon-btn" aria-label="搜索手记" title="搜索手记" aria-haspopup="dialog" @click="searching = true">
          <Search :size="20" />
        </button>
        <ThemePicker />
        <RouterLink
          class="account-link" :aria-label="viewer ? '我的账号' : '登录'"
          :to="accountLink"
        >
          <UserRound :size="17" /><span>{{ viewer ? '我的账号' : '登录' }}</span>
        </RouterLink>
      </div>
    </div>
  </header>
  <ElDrawer v-model="open" direction="ltr" size="min(82%, 315px)" title="网站导航" class="mobile-nav" @open="recheck">
    <template #header="{ titleId }">
      <span :id="titleId" class="brand"><img src="/mark.svg" width="36" height="34" alt="" /> Arayashiki</span>
    </template>
    <SiteNav @navigate="closeDrawer" />
  </ElDrawer>
  <JournalSearch v-if="searching" @close="searching = false" />
  <main id="main" :class="{ 'wrap page': route.path !== '/' }" tabindex="-1">
    <AudioPlayback>
      <RouterView v-if="allowed" :key="route.path === '/admin' ? viewer?.username : undefined" />
    </AudioPlayback>
  </main>
  <footer class="wrap colophon">
    <span>
      <img src="/mark.svg" width="31" height="29" alt="" /> © {{ new Date().getFullYear() }} Taburiss
      <a class="more" href="https://github.com/SuzukageHotori/arayashiki" target="_blank" rel="noopener noreferrer"
        aria-label="在新标签页中查看本站的 GitHub 源码">
        <Github :size="15" /> GitHub
      </a>
    </span>
    <button class="more" @click="backToTop">回到顶部 <ArrowUp :size="15" /></button>
  </footer>
</template>
