<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { Plus, Search, X } from 'lucide-vue-next'
import { adminRequest } from '../lib/admin'
import { describePermissions, formatTime } from '../lib/access'
import AccountDialog from './AccountDialog.vue'
import RoleDialog from './RoleDialog.vue'

const props = defineProps({ target: String })
const emit = defineEmits(['denied'])
const tab = ref('accounts')
const accounts = ref([])
const roles = ref([])
const query = ref('')
const roleFilter = ref('')
const status = ref('')
const busy = ref(false)
const notice = ref('')
const error = ref('')
const dialog = ref(null)
const editing = ref(null)
const heading = ref(null)

const filtered = computed(() => {
  const term = query.value.trim().toLowerCase()
  return accounts.value.filter((a) =>
    (!term || a.username.includes(term) || a.nickname.toLowerCase().includes(term)) &&
    (!roleFilter.value || a.role === roleFilter.value) &&
    (!status.value || a.disabled === (status.value === 'disabled')))
})
const counts = computed(() => {
  const totals = new Map()
  for (const a of accounts.value) totals.set(a.role, (totals.get(a.role) || 0) + 1)
  return totals
})

function switchTab(key) {
  tab.value = key
  error.value = ''
  notice.value = ''
}
async function open(title, item = null, copy = false) {
  notice.value = error.value = ''
  editing.value = { title, item, copy }
  await nextTick()
  dialog.value.showModal()
}
function close() {
  dialog.value.close()
  editing.value = null
  error.value = ''
}
async function refresh() {
  const data = await adminRequest('/admin/access')
  accounts.value = data.accounts
  roles.value = data.roles
  if (roleFilter.value && !data.roles.some((r) => r.name === roleFilter.value)) roleFilter.value = ''
}
function report(e) {
  if ([401, 403].includes(e.status)) emit('denied')
  error.value = e instanceof TypeError ? '连接失败，请稍后重试' : e.message
}
async function load() {
  busy.value = true
  error.value = ''
  try {
    await refresh()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function save({ path, method, body, message }) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await adminRequest('/admin/access' + path, method, body)
    close()
    notice.value = message
    await load()
    heading.value?.focus({ preventScroll: true })
    heading.value?.scrollIntoView({ block: 'nearest' })
  } catch (e) {
    report(e)
    if (e.status === 409) {
      try {
        await refresh()
      } catch (reloadError) {
        report(reloadError)
      }
    }
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  await load()
  if (props.target && !error.value) {
    const account = accounts.value.find((a) => a.username === props.target)
    if (account) open('管理账号', account)
    else error.value = '找不到该评论对应的账号'
  }
})
</script>

<template>
  <section class="paper access" :aria-busy="busy">
    <div class="list-head" ref="heading" tabindex="-1">
      <div class="access-tabs">
        <button v-for="(label, key) in { accounts: '账号管理', roles: '角色管理' }"
          :key="key" :aria-pressed="tab === key" :disabled="busy || !roles.length" @click="switchTab(key)">
          {{ label }} <span>{{ key === 'accounts' ? accounts.length : roles.length }}</span>
        </button>
      </div>
      <ElButton type="primary" :disabled="busy || !roles.length"
        @click="open(tab === 'accounts' ? '创建账号' : '创建角色')">
        <Plus :size="16" />{{ tab === 'accounts' ? '创建账号' : '创建角色' }}
      </ElButton>
    </div>
    <p v-if="notice" class="feedback" role="status">{{ notice }}</p>
    <p v-if="error && !editing" role="alert" class="feedback invalid">
      {{ error }} <button @click="load">刷新列表</button>
    </p>
    <template v-if="tab === 'accounts'">
      <div class="access-filters">
        <label><Search :size="16" />
          <input v-model="query" type="search" aria-label="搜索账号或昵称" placeholder="搜索账号或昵称" />
        </label>
        <select v-model="roleFilter" aria-label="筛选角色">
          <option value="">全部角色</option>
          <option>站主</option>
          <option v-for="r in roles" :key="r.name">{{ r.name }}</option>
        </select>
        <select v-model="status" aria-label="筛选状态">
          <option value="">全部状态</option>
          <option value="enabled">正常</option>
          <option value="disabled">已禁用</option>
        </select>
      </div>
      <div class="account-grid columns" aria-hidden="true">
        <span>账号 / 昵称</span><span>角色</span><span>状态</span><span>最近登录</span><span>操作</span>
      </div>
      <div v-for="a in filtered" :key="a.username" class="account-grid account-row">
        <div class="row-info">
          <strong>{{ a.username }}</strong>
          <small v-if="a.nickname !== a.username">{{ a.nickname }}</small>
        </div>
        <span>{{ a.role }}</span>
        <div class="status-pair">
          <span class="badge" :class="a.disabled ? 'concealed' : 'visible'">{{ a.disabled ? '已禁用' : '正常' }}</span>
          <span v-if="a.must_change_password" class="badge pending">待改密</span>
        </div>
        <small><span class="mobile-label">最近登录 </span>{{ formatTime(a.last_login) }}</small>
        <RouterLink v-if="a.username === 'admin'" class="more" to="/account">我的账号</RouterLink>
        <ElButton v-else :disabled="busy" :aria-label="'管理 ' + a.username" @click="open('管理账号', a)">管理</ElButton>
      </div>
      <p v-if="!busy && !filtered.length && !error" role="status">没有符合条件的账号</p>
    </template>
    <template v-else>
      <div v-for="r in roles" :key="r.name" class="role-row">
        <div class="row-info">
          <div class="role-title">
            <strong>{{ r.name }}</strong>
            <span v-if="!r.custom" class="badge">系统预设</span>
            <span>{{ counts.get(r.name) || 0 }} 人</span>
          </div>
          <small>{{ describePermissions(r) }}</small>
        </div>
        <div class="edit-actions">
          <ElButton :disabled="busy" @click="open('复制角色', r, true)">复制</ElButton>
          <ElButton v-if="r.custom" :disabled="busy" @click="open('编辑角色', r)">编辑</ElButton>
        </div>
      </div>
    </template>
    <dialog ref="dialog" aria-labelledby="access-title" @cancel.prevent="!busy && close()">
      <template v-if="editing">
        <div class="list-head">
          <h2 id="access-title">{{ editing.title }}</h2>
          <button aria-label="关闭" :disabled="busy" @click="close"><X :size="20" /></button>
        </div>
        <fieldset :disabled="busy">
          <AccountDialog v-if="tab === 'accounts'" :account="editing.item" :roles="roles"
            :latest="accounts.find(a => a.username === editing.item?.username)"
            @cancel="close" @save="save" @review="error = ''" />
          <RoleDialog v-else :role="editing.item" :copy="editing.copy" :counts="counts"
            :latest="roles.find(r => r.id === editing.item?.id)"
            @cancel="close" @save="save" @review="error = ''" />
        </fieldset>
        <p v-if="error" role="alert" class="feedback invalid">{{ error }}</p>
      </template>
    </dialog>
  </section>
</template>

<style src="../access.css"></style>
