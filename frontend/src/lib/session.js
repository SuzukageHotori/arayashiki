import { computed, shallowRef } from 'vue'
import { adminRequest } from './admin'

export const viewer = shallowRef(null)
export const loginNotice = shallowRef('')
let pending = null

const modules = [
  { key: 'articles', label: '文章管理', permission: 'articles.edit' },
  { key: 'novels', label: '小说管理', permission: 'novels.edit' },
  { key: 'asmr', label: 'ASMR 管理', permission: 'asmr.edit' },
  { key: 'music', label: '音乐管理', permission: 'music.edit' },
  { key: 'comments', label: '评论审核', permission: 'comments.moderate' },
]

export const adminTabs = computed(() => {
  const tabs = modules.filter((module) => viewer.value?.permissions.includes(module.permission))
  if (viewer.value?.owner) tabs.push({ key: 'access', label: '角色与账号' })
  return tabs
})

export function canView(permission) {
  if (permission === 'admin') return adminTabs.value.length > 0
  if (permission === 'account') return Boolean(viewer.value)
  return !permission || viewer.value?.permissions.includes(permission) === true
}

export function setViewer(user) {
  pending = null
  viewer.value = user
}

export function refreshViewer() {
  if (pending) return pending
  const request = adminRequest('/auth/me').then(
    (user) => {
      if (pending === request) setViewer(user)
      return viewer.value
    },
    (error) => {
      if (pending !== request) return viewer.value
      setViewer(null)
      if (error.status !== 401) throw error
      return null
    },
  )
  pending = request
  return request
}
