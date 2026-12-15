import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import { sections } from './sections'
import { canView, refreshViewer, viewer } from './lib/session'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('./views/Account.vue'), meta: { label: '登录' } },
    { path: '/account', component: () => import('./views/Account.vue'), meta: { label: '我的账号', permission: 'account' } },
    ...sections.map(({ path, component, label, permission }) => ({
      path,
      component,
      meta: { label, permission },
    })),
    {
      path: '/novels/:bookId/:chapterId?',
      component: () => import('./views/Novels.vue'),
      meta: { label: '小说', permission: 'novels.view' },
    },
    {
      path: '/asmr/:workId',
      component: () => import('./views/Asmr.vue'),
      meta: { label: 'ASMR', permission: 'asmr.view' },
    },
    {
      path: '/music/:workId',
      component: () => import('./views/Music.vue'),
      meta: { label: '音乐', permission: 'music.view' },
    },
    {
      path: '/journal/:slug',
      component: () => import('./views/Article.vue'),
      meta: { label: '手记' },
    },
    {
      path: '/:pathMatch(.*)*',
      component: () => import('./views/Missing.vue'),
      meta: { label: '页面不存在' },
    },
  ],
  scrollBehavior: (_to, _from, saved) => saved || { top: 0 },
})
router.beforeEach(async (to) => {
  const checking = refreshViewer().catch(() => null)
  if (!to.meta.permission && to.path !== '/login' && !viewer.value?.must_change_password) return
  await checking
  if (viewer.value?.must_change_password && to.path !== '/account') return { path: '/account', replace: true }
  if (to.path === '/login' && viewer.value) return { path: '/account', replace: true }
  if (to.meta.permission && !viewer.value)
    return { path: '/login', query: { next: to.fullPath }, replace: true }
  if (!canView(to.meta.permission)) return { path: '/', replace: true }
})
router.afterEach((to) => {
  document.title = to.meta.label + ' · 海风手记'
})
createApp(App).use(router).mount('#app')
