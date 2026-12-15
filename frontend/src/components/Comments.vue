<script setup>
import { computed, onMounted, ref } from 'vue'
import { MessageCircle } from 'lucide-vue-next'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import { adminRequest } from '../lib/admin'
import { viewer, setViewer } from '../lib/session'

const props = defineProps({ slug: String, moderation: Boolean })
const emit = defineEmits(['denied', 'manage'])
const labels = { pending: '待审核', approved: '已公开', rejected: '已隐藏' }
const status = ref('pending')
const comments = ref([])
const next = ref(null)
const loaded = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const text = ref('')
const path = computed(() =>
  props.moderation
    ? '/admin/comments'
    : '/articles/' + encodeURIComponent(props.slug) + '/comments',
)

async function run(action) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    await action()
  } catch (e) {
    error.value = e.status === 429 ? '提交过于频繁，请稍后再试' : e.message
    if (!props.moderation && e.status === 401) setViewer(null)
    if (props.moderation && [401, 403].includes(e.status)) emit('denied')
  } finally {
    busy.value = false
  }
}

function load(more = false, filter = status.value) {
  return run(async () => {
    if (!more) {
      status.value = filter
      comments.value = []
      next.value = null
      loaded.value = false
    }
    const params = new URLSearchParams()
    if (props.moderation) params.set('status', status.value)
    if (more) params.set('before', next.value)
    const result = await adminRequest(path.value + '?' + params)
    comments.value.push(...result.items)
    next.value = result.next
    loaded.value = true
  })
}

function review(item, target) {
  return run(async () => {
    await adminRequest(path.value + '/' + item.id, 'PATCH', {
      previous: item.status,
      status: target,
    })
    comments.value = comments.value.filter((c) => c.id !== item.id)
    notice.value = target === 'approved' ? '评论已公开' : '评论已隐藏'
  })
}

function submit() {
  return run(async () => {
    await adminRequest(path.value, 'POST', {
      text: text.value.trim(),
    })
    text.value = ''
    notice.value = '评论已提交，审核通过后将在这里展示。'
  })
}

onMounted(() => load())
</script>
<template>
  <section class="discussion" :aria-busy="busy">
    <div class="discussion-head">
      <h2><MessageCircle :size="21" /> {{ moderation ? '评论审核' : '文章评论' }}</h2>
      <button
        v-if="moderation"
        type="button"
        class="quiet"
        :disabled="busy"
        @click="load()"
      >
        刷新列表
      </button>
    </div>
    <div v-if="moderation" class="comment-filters">
      <button
        v-for="(label, key) in labels"
        :key="key"
        :aria-pressed="status === key"
        :disabled="busy"
        @click="load(false, key)"
      >
        {{ label }}
      </button>
    </div>
    <form v-else-if="viewer" class="comment-form" @submit.prevent="submit">
      <small>以「{{ viewer.nickname }}」发表评论</small>
      <label>
        评论内容
        <textarea
          v-model.trim="text"
          rows="3"
          maxlength="2000"
          required
          placeholder="写下你的想法"
        ></textarea>
      </label>
      <div class="discussion-head">
        <small>审核通过后公开</small>
        <ElButton type="primary" native-type="submit" :disabled="busy">
          提交评论
        </ElButton>
      </div>
    </form>
    <p v-else>
      <RouterLink class="more" :to="{ path: '/login', query: { next: $route.fullPath } }">
        登录后发表评论
      </RouterLink>
    </p>
    <p v-if="error" role="alert" class="comment-error">
      {{ error }}
      <button class="quiet" :disabled="busy" @click="load()">
        重新加载列表
      </button>
    </p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <p v-if="!loaded && busy" role="status">加载中…</p>
    <p v-if="loaded && !comments.length" class="muted">
      {{ moderation ? '此状态下暂无评论。' : '还没有公开评论。' }}
    </p>
    <section v-for="c in comments" :key="c.id" class="comment-row">
      <div class="comment-meta">
        <strong>{{ c.nickname }}</strong>
        <small v-if="moderation && c.author">账号 {{ c.author }}</small>
        <button v-if="moderation && c.author && viewer?.owner && c.author !== 'admin'"
          type="button" class="quiet" :disabled="busy" @click="emit('manage', c.author)">管理账号</button>
        <time :datetime="c.created">
          {{ new Date(c.created).toLocaleString('zh-CN') }}
        </time>
      </div>
      <RouterLink
        v-if="moderation"
        class="more"
        :to="'/journal/' + encodeURIComponent(c.slug)"
      >
        《{{ c.title }}》
      </RouterLink>
      <p>{{ c.text }}</p>
      <div v-if="moderation" class="review-actions">
        <ElButton
          v-if="c.status !== 'approved'"
          :disabled="busy"
          @click="review(c, 'approved')"
        >
          通过并公开
        </ElButton>
        <ElButton
          v-if="c.status !== 'rejected'"
          :disabled="busy"
          @click="review(c, 'rejected')"
        >
          {{ c.status === 'approved' ? '隐藏评论' : '不通过' }}
        </ElButton>
      </div>
    </section>
    <ElButton v-if="next" :disabled="busy" @click="load(true)">
      加载更多评论
    </ElButton>
  </section>
</template>
<style scoped>
.discussion {
  max-width: 760px;
  box-shadow: var(--shadow);
  margin: 35px auto;
  background: var(--panel);
  border: 1px solid var(--line);
  padding: clamp(16px, 3vw, 30px);
  border-radius: 12px;
}
.admin-area .discussion {
  max-width: none;
  margin: 0;
}
.discussion h2 {
  display: flex;
  align-items: center;
  gap: 9px;
  font: 600 23px var(--serif);
  margin: 0;
}
.discussion-head,
.comment-meta,
.comment-filters,
.review-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.discussion-head {
  justify-content: space-between;
}
.comment-form {
  display: grid;
  gap: 12px;
  margin: 18px 0;
}
.comment-form label {
  display: grid;
  gap: 5px;
  font-size: 14px;
}
.comment-form textarea {
  color: inherit;
  font: inherit;
  width: 100%;
  padding: 9px 12px;
  border: 1px solid var(--line);
  border-radius: 6px;
}
.comment-form textarea {
  background: var(--wash);
  resize: vertical;
}
.discussion small,
.muted,
time {
  color: var(--muted);
  font-size: 13px;
}
.comment-row {
  padding: 16px 0;
  border-top: 1px solid var(--line);
  overflow-wrap: anywhere;
}
.comment-row p {
  white-space: pre-wrap;
  line-height: 1.7;
  margin: 8px 0;
}
.comment-filters {
  margin: 18px 0;
  gap: 6px;
}
.comment-filters button,
.quiet {
  border: 1px solid var(--line);
  border-radius: 22px;
  background: var(--panel);
  padding: 6px 10px;
  font-size: 13px;
}
.comment-filters [aria-pressed='true'] {
  color: white;
  background: var(--action);
}
.comment-error {
  color: var(--danger);
}
</style>
