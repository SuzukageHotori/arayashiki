<script setup>
import { computed, nextTick, ref } from 'vue'
import { ElButton } from 'element-plus'
import { describePermissions, formatTime } from '../lib/access'

const props = defineProps({ account: Object, latest: Object, roles: Array })
const emit = defineEmits(['save', 'cancel', 'review'])
const mode = ref(props.account ? 'role' : 'create')
const username = ref(props.account?.username || '')
const assigned = ref(props.account?.role || '普通用户')
const password = ref('')
const confirmation = ref('')
const show = ref(false)
const temporary = ref(true)
const error = ref('')
const revision = ref(props.account?.revision)
const conflict = computed(() => props.account && revision.value !== props.latest?.revision)
const selected = computed(() => props.roles.find(r => r.name === assigned.value))
const actions = computed(() => ({
  create: '创建账号', role: '保存角色', password: '重置密码',
  logout: '强制下线', status: props.latest?.disabled ? '启用账号' : '禁用账号',
}))
const invalid = computed(() => conflict.value ||
  (mode.value === 'role' && assigned.value === props.latest.role) ||
  (['create', 'role'].includes(mode.value) && !selected.value))
const form = ref(null)

async function switchMode(value) {
  emit('review')
  mode.value = value
  password.value = confirmation.value = error.value = ''
  show.value = false
  temporary.value = true
  await nextTick()
  form.value.querySelector('input, select, button')?.focus()
}
function generate() {
  const bytes = crypto.getRandomValues(new Uint8Array(18))
  password.value = confirmation.value = btoa(String.fromCharCode(...bytes))
  show.value = true
  error.value = ''
}
function review() {
  revision.value = props.latest.revision
  emit('review')
}
function submit() {
  if (invalid.value) return
  const create = mode.value === 'create'
  const body = create ? { username: username.value } : { revision: revision.value }
  if (create || mode.value === 'password') {
    if (password.value !== confirmation.value) {
      error.value = '两次输入的密码不一致'
      return
    }
    body.password = password.value
    body.must_change_password = temporary.value
  }
  if (create || mode.value === 'role') {
    body.role = assigned.value
    if (selected.value.custom) {
      const { id, revision } = selected.value
      body.custom_role = { id, revision }
    }
  }
  if (mode.value === 'status') body.disabled = !props.latest.disabled
  error.value = ''
  emit('save', {
    path: create ? '/accounts' : '/accounts/' + encodeURIComponent(username.value) + '/' + mode.value,
    method: ['role', 'status'].includes(mode.value) ? 'PUT' : 'POST',
    body, message: username.value + ' · ' + actions.value[mode.value] + '成功',
  })
}
</script>

<template>
  <div v-if="latest" class="account-detail">
    <strong>{{ latest.username }}</strong>
    <template v-if="latest.nickname !== latest.username"> · {{ latest.nickname }}</template>
    · {{ latest.role }}
    <small>{{ latest.disabled ? '已禁用' : '正常' }}{{ latest.must_change_password ? ' · 待改密' : '' }}</small>
    <small>创建时间 {{ formatTime(latest.created) }}　最近登录 {{ formatTime(latest.last_login) }}</small>
  </div>
  <form ref="form" class="access-form" @submit.prevent="submit">
    <label v-if="mode === 'create'">账号名称
      <input v-model.trim="username" autofocus autocomplete="off" required pattern="[a-z0-9_\-]{3,64}"
        maxlength="64" title="3 至 64 个小写字母、数字、下划线或连字符" placeholder="小写字母、数字、下划线或连字符" />
    </label>
    <div v-if="mode === 'role' || mode === 'create'">
      <label>分配角色
        <select v-model="assigned" required>
          <option v-for="r in roles" :key="r.name">{{ r.name }}</option>
        </select>
      </label>
      <small>{{ describePermissions(selected) }}</small>
    </div>
    <template v-if="mode === 'create' || mode === 'password'">
      <p v-if="mode === 'password'" class="feedback">重置后，原密码和现有登录会话立即失效。账号的启用状态不变。</p>
      <label>{{ mode === 'create' ? '初始密码' : '新密码' }}
        <input v-model="password" :type="show ? 'text' : 'password'" required minlength="8" maxlength="128"
          placeholder="至少 8 位" autocomplete="new-password" />
      </label>
      <label>确认密码
        <input v-model="confirmation" :type="show ? 'text' : 'password'" required minlength="8" maxlength="128"
          autocomplete="new-password" />
      </label>
      <div class="password-tools">
        <button type="button" @click="generate">随机生成密码</button>
        <button type="button" :aria-pressed="show" @click="show = !show">{{ show ? '隐藏密码' : '显示密码' }}</button>
      </div>
      <small>请在提交前记下密码，保存后无法查看。</small>
      <label class="check"><input v-model="temporary" type="checkbox" />下次登录时要求修改密码</label>
    </template>
    <p v-if="mode === 'logout'" class="feedback">确认让 {{ username }} 下线？当前会话将立即失效，用户可凭原密码重新登录。</p>
    <p v-if="mode === 'status'" class="feedback" :class="{ invalid: !latest.disabled }">
      {{ latest.disabled ? '启用后，用户可按原角色权限重新登录。' : '禁用后，用户将立即下线且无法登录。保留原有角色和历史评论。' }}
    </p>
    <p v-if="error" class="feedback invalid" role="alert">{{ error }}</p>
    <div v-if="conflict" class="feedback invalid">
      账号信息已更新，请核对上方的最新状态。
      <button type="button" @click="review">已核对，保留输入</button>
    </div>
    <div class="edit-actions">
      <ElButton @click="['role', 'create'].includes(mode) ? emit('cancel') : switchMode('role')">取消</ElButton>
      <ElButton native-type="submit" :type="mode === 'status' && !latest.disabled ? 'danger' : 'primary'"
        :disabled="invalid">{{ actions[mode] }}</ElButton>
    </div>
    <template v-if="mode === 'role'">
      <div class="account-tools-row">
        <ElButton @click="switchMode('password')">重置密码</ElButton>
        <ElButton v-if="!latest.disabled" @click="switchMode('logout')">强制下线</ElButton>
        <ElButton :class="{ dangerous: !latest.disabled }" @click="switchMode('status')">{{ actions.status }}</ElButton>
      </div>
      <details v-if="latest.history.length">
        <summary>最近的站主管理记录</summary>
        <small v-for="(event, index) in [...latest.history].reverse()" :key="index">
          {{ formatTime(event.time) }} · {{ event.action }}
        </small>
      </details>
    </template>
  </form>
</template>
