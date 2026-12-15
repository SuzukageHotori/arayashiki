<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { ArrowRight } from 'lucide-vue-next'
import { adminRequest } from '../lib/admin'
import { canView, loginNotice, setViewer, viewer } from '../lib/session'

const route = useRoute()
const router = useRouter()
const username = ref('')
const password = ref('')
const replacement = ref('')
const confirmation = ref('')
const nickname = ref('')
const notice = ref('')
watch(() => viewer.value?.nickname, (value) => { nickname.value = value ?? '' }, { immediate: true })
const busy = ref(false)
const error = ref('')

async function submit(action) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    if (action === 'login') {
      const session = await adminRequest('/auth/login', 'POST', {
        username: username.value,
        password: password.value,
      })
      loginNotice.value = ''
      setViewer(session)
      password.value = ''
      if (session.must_change_password) return await router.replace('/account')
      const next = route.query.next
      const dest = typeof next === 'string' && /^\/(?!\/)/.test(next) && !next.includes('\\')
        ? router.resolve(next) : null
      await router.replace(dest && dest.path !== '/login' && canView(dest.meta.permission) ? dest.fullPath : '/')
    } else if (action === 'nickname') {
      const session = await adminRequest('/auth/nickname', 'PUT', { nickname: nickname.value })
      setViewer(session)
      nickname.value = session.nickname
      notice.value = '昵称已保存'
    } else {
      if (action === 'password') {
        if (viewer.value.must_change_password && confirmation.value !== replacement.value)
          throw new Error('两次输入的新密码不一致')
        await adminRequest('/auth/password', 'POST', { current: password.value, replacement: replacement.value })
      } else {
        await adminRequest('/auth/logout', 'POST')
      }
      password.value = replacement.value = confirmation.value = ''
      loginNotice.value = action === 'password' ? '密码已更新，请重新登录。' : '已退出登录。'
      setViewer(null)
    }
  } catch (e) {
    if (action !== 'login' && e.status === 401) setViewer(null)
    error.value = e instanceof TypeError ? '连接失败，请稍后重试' : e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="admin-area">
    <section class="login-panel" :aria-busy="busy">
      <div class="login-photo" aria-hidden="true"></div>
      <form v-if="route.path === '/login'" class="login-form" @submit.prevent="submit('login')">
        <div class="collection-title"><h1 class="page-title">登录</h1><span class="hand" lang="en">Welcome back</span></div>
        <p v-if="loginNotice" class="feedback" role="status">{{ loginNotice }}</p>
        <label>账号<input v-model.trim="username" placeholder="输入账号" autocomplete="username" required maxlength="64" /></label>
        <label>密码<input v-model="password" placeholder="输入密码" type="password" autocomplete="current-password" required maxlength="128" /></label>
        <p v-if="error" class="feedback invalid" role="alert">{{ error }}</p>
        <ElButton type="primary" native-type="submit" :loading="busy">登录 <ArrowRight :size="17" /></ElButton>
      </form>
      <div v-else-if="viewer" class="login-form">
        <div class="collection-title"><h1 class="page-title">我的账号</h1><span class="hand" lang="en">Account</span></div>
        <div class="list-head">
          <span>{{ viewer.username }} · {{ viewer.role }}</span>
          <ElButton native-type="button" :disabled="busy" @click="submit('logout')">退出登录</ElButton>
        </div>
        <p v-if="viewer.must_change_password" role="status" class="feedback">你正在使用临时密码。请先设置自己的新密码，再重新登录。</p>
        <form v-else class="password-form" @submit.prevent="submit('nickname')">
          <label>评论昵称<input v-model.trim="nickname" autocomplete="nickname" required maxlength="64" /></label>
          <ElButton native-type="submit" type="primary" :disabled="busy || !nickname || nickname === viewer.nickname">保存昵称</ElButton>
          <p v-if="notice" class="feedback" role="status">{{ notice }}</p>
        </form>
        <form class="password-form" @submit.prevent="submit('password')">
          <h2>修改密码</h2>
          <label>{{ viewer.must_change_password ? '临时密码' : '当前密码' }}<input v-model="password" type="password" autocomplete="current-password" required maxlength="128" /></label>
          <label>新密码（至少 8 位）<input v-model="replacement" type="password" autocomplete="new-password" required minlength="8" maxlength="128" /></label>
          <label v-if="viewer.must_change_password">确认新密码<input v-model="confirmation" type="password" autocomplete="new-password" required minlength="8" maxlength="128" /></label>
          <ElButton type="primary" native-type="submit" :disabled="busy">更新密码</ElButton>
        </form>
        <p v-if="error" class="feedback invalid" role="alert">{{ error }}</p>
      </div>
    </section>
  </div>
</template>

<style src="../admin.css"></style>
