<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { adminRequest } from '../lib/admin'

const emit = defineEmits(['denied'])
const names = {
  'articles.edit': '编辑文章',
  'articles.publish': '发布文章',
  'comments.moderate': '审核评论',
  'novels.view': '查看小说',
  'novels.edit': '编辑小说',
  'novels.publish': '发布小说',
  'music.view': '查看音乐',
  'music.edit': '编辑音乐',
  'music.publish': '发布音乐',
  'asmr.view': '查看 ASMR',
  'asmr.edit': '编辑 ASMR',
  'asmr.publish': '发布 ASMR',
}
const publishPermissions = {
  'music.publish': 'music.edit',
  'articles.publish': 'articles.edit',
  'novels.publish': 'novels.edit',
  'asmr.publish': 'asmr.edit',
}
const tab = ref('roles')
const roles = ref([])
const accounts = ref([])
const roleName = ref('')
const permissions = ref([])
const editing = ref(null)
const username = ref('')
const password = ref('')
const assigned = ref('')
const choices = ref({})
const busy = ref(false)
const loaded = ref(false)
const error = ref('')
const notice = ref('')
const custom = computed(() => editing.value !== null)

async function run(fn) {
  if (busy.value) return
  error.value = notice.value = ''
  busy.value = true
  try {
    await fn()
  } catch (e) {
    error.value = e.message
    if ([401, 403].includes(e.status)) emit('denied')
  } finally {
    busy.value = false
  }
}
async function refresh() {
  const data = await adminRequest('/admin/access')
  roles.value = data.roles
  accounts.value = data.accounts
  assigned.value ||= data.roles[0]?.name
  choices.value = Object.fromEntries(
    data.accounts.map((a) => [a.username, a.role]),
  )
  loaded.value = true
}
function select(role = null) {
  editing.value = role
  roleName.value = role?.name || ''
  permissions.value = [...(role?.permissions || [])]
}
function toggle(key, on) {
  const values = new Set(permissions.value)
  if (on) values.add(key)
  else values.delete(key)
  for (const [publish, edit] of Object.entries(publishPermissions)) {
    if (key === publish && on) values.add(edit)
    if (key === edit && !on) values.delete(publish)
  }
  permissions.value = [...values]
}
function saveRole() {
  run(async () => {
    const body = { name: roleName.value.trim(), permissions: permissions.value }
    if (custom.value) body.previous = editing.value.permissions
    await adminRequest(
      '/admin/access/roles',
      custom.value ? 'PUT' : 'POST',
      body,
    )
    select()
    await refresh()
    notice.value = '角色已保存'
  })
}
function createAccount() {
  run(async () => {
    await adminRequest('/admin/access/accounts', 'POST', {
      username: username.value.trim(),
      password: password.value,
      role: assigned.value,
    })
    username.value = password.value = ''
    await refresh()
    notice.value = '账号已创建'
  })
}
function changeRole(a) {
  run(async () => {
    await adminRequest(
      '/admin/access/accounts/' + encodeURIComponent(a.username) + '/role',
      'PUT',
      { role: choices.value[a.username], previous: a.role },
    )
    await refresh()
    notice.value = '账号角色已更新'
  })
}
onMounted(() => run(refresh))
</script>
<template>
  <section class="paper access" :aria-busy="busy">
    <div class="access-tabs">
      <button
        v-for="(label, key) in { roles: '角色管理', accounts: '账号管理' }"
        :key="key"
        :aria-pressed="tab === key"
        :disabled="busy"
        @click="tab = key"
      >
        {{ label }}
      </button>
    </div>
    <p v-if="error" role="alert" class="feedback invalid">
      {{ error }}
      <button type="button" @click="run(refresh)">刷新列表</button>
    </p>
    <p v-if="notice" role="status" class="feedback">{{ notice }}</p>
    <template v-if="loaded && tab === 'roles'">
      <form @submit.prevent="saveRole">
        <h2>{{ custom ? '编辑角色' : '创建角色' }}</h2>
        <label>
          角色名称
          <input
            v-model.trim="roleName"
            maxlength="40"
            required
            :disabled="busy || custom"
          />
        </label>
        <fieldset>
          <legend>授予权限</legend>
          <label v-for="(label, key) in names" :key="key">
            <input
              type="checkbox"
              :checked="permissions.includes(key)"
              :disabled="busy"
              @change="toggle(key, $event.target.checked)"
            />
            {{ label }}
          </label>
        </fieldset>
        <div>
          <ElButton type="primary" native-type="submit" :disabled="busy">
            {{ custom ? '保存权限' : '创建角色' }}
          </ElButton>
          <ElButton v-if="custom" :disabled="busy" @click="select()">
            取消编辑
          </ElButton>
        </div>
      </form>
      <h2>现有角色</h2>
      <div v-for="r in roles" :key="r.name" class="access-row">
        <div>
          <strong>{{ r.name }}</strong>
          <small>
            {{ r.permissions.map((p) => names[p]).join('、') || '无业务权限' }}
          </small>
        </div>
        <ElButton v-if="r.custom" :disabled="busy" @click="select(r)">
          编辑权限
        </ElButton>
      </div>
    </template>
    <template v-else-if="loaded">
      <form @submit.prevent="createAccount">
        <h2>创建账号</h2>
        <label>
          账号名称
          <input
            v-model.trim="username"
            pattern="[a-z0-9_\-]{3,64}"
            title="3 至 64 个小写字母、数字、下划线或连字符"
            autocomplete="off"
            required
          />
        </label>
        <label>
          初始密码
          <input
            v-model="password"
            type="password"
            minlength="8"
            maxlength="128"
            required
            autocomplete="new-password"
            placeholder="至少 8 位"
          />
        </label>
        <label>
          分配角色
          <select v-model="assigned">
            <option v-for="r in roles" :key="r.name">{{ r.name }}</option>
          </select>
        </label>
        <div>
          <ElButton type="primary" native-type="submit" :disabled="busy">
            创建账号
          </ElButton>
        </div>
      </form>
      <h2>已有账号</h2>
      <div v-for="a in accounts" :key="a.username" class="access-row">
        <strong>{{ a.username }}</strong>
        <small v-if="a.username === 'admin'">站主</small>
        <div v-else class="assignment">
          <select
            v-model="choices[a.username]"
            :aria-label="a.username + ' 的角色'"
          >
            <option v-for="r in roles" :key="r.name">{{ r.name }}</option>
          </select>
          <ElButton
            :disabled="busy || choices[a.username] === a.role"
            @click="changeRole(a)"
          >
            保存角色
          </ElButton>
        </div>
      </div>
    </template>
  </section>
</template>
<style scoped>
.access-tabs,
.assignment,
.access-row,
.access fieldset {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.access-tabs button {
  padding: 7px 14px;
  border: 1px solid var(--line);
  background: var(--panel);
  border-radius: 6px;
}
.access-tabs [aria-pressed='true'] {
  background: var(--action);
  color: white;
}
.access h2 {
  font: 600 21px var(--serif);
  margin: 18px 0 6px;
}
.access form {
  display: grid;
  gap: 14px;
  max-width: 540px;
  margin-bottom: 26px;
}
.access select {
  max-width: 100%;
  font: inherit;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--panel);
  color: inherit;
}
.access fieldset {
  border: 0;
  padding: 0;
  margin: 0;
}
.access legend {
  font-size: 14px;
  margin-bottom: 8px;
}
.access fieldset label {
  display: flex;
  align-items: center;
}
.access input[type='checkbox'] {
  width: auto;
  accent-color: var(--accent);
}
.access-row {
  justify-content: space-between;
  padding: 14px 0;
  border-bottom: 1px solid var(--line);
  overflow-wrap: anywhere;
}
.access-row small {
  display: block;
  margin-top: 4px;
  color: var(--muted);
}
</style>
