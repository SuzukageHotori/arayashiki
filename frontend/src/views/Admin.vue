<script setup>
import { computed, defineAsyncComponent, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { ElButton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import {
  ArrowLeft,
  BookOpen,
  ChevronRight,
  Disc3,
  Headphones,
  Library,
  MessagesSquare,
  UsersRound,
  FilePenLine,
  Plus,
} from 'lucide-vue-next'
import VisibilitySwitch from '../components/VisibilitySwitch.vue'
import AccessManager from '../components/AccessManager.vue'
import Comments from '../components/Comments.vue'
import CoverPicker from '../components/CoverPicker.vue'
import { adminRequest, newArticle, setVisibility } from '../lib/admin'
import { adminTabs as tabs, canView as can, refreshViewer, setViewer, viewer } from '../lib/session'

const NovelManager = defineAsyncComponent(() => import('../components/NovelManager.vue'))
const AudioManager = defineAsyncComponent(() => import('../components/AudioManager.vue'))
const audioManager = ref(null)
const moduleIcons = {
  articles: FilePenLine, novels: Library, asmr: Headphones,
  music: Disc3, comments: MessagesSquare, access: UsersRound,
}
const tab = ref('')
const targetAccount = ref('')
const novelManager = ref(null)

async function syncAccess() {
  await refreshViewer()
  await loadList()
}
function switchTab(key, username = '') {
  if (key === tab.value || !allowLeave()) return
  targetAccount.value = username
  tab.value = key
  error.value = notice.value = ''
  if (key === 'articles') run(loadList)
}
const ready = ref(false)
const busy = ref(false)
const panel = ref('list')
const articles = ref([])
const listLoaded = ref(false)
const draft = ref(null)
const croppedCover = shallowRef(null)
const baseline = ref('')
const error = ref('')
const notice = ref('')
const dirty = computed(
  () => draft.value && (croppedCover.value !== null || JSON.stringify(draft.value) !== baseline.value),
)

async function run(task) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await task()
  } catch (e) {
    if (e.status === 401) {
      setViewer(null)
    } else if (e.status === 403) {
      await refreshViewer().catch(() => {})
      error.value = '权限已更新，请检查当前可用操作'
    } else {
      error.value = e instanceof TypeError ? '连接失败，请稍后重试' : e.message
    }
  } finally {
    busy.value = false
    ready.value = true
  }
}

async function loadList() {
  if (!can('articles.edit') || tab.value !== 'articles') return
  listLoaded.value = false
  articles.value = await adminRequest('/admin/articles')
  listLoaded.value = true
}

watch(tabs, (available) => {
  if (!available.some((item) => item.key === tab.value)) {
    tab.value = available[0]?.key || ''
    panel.value = 'list'
    draft.value = null
    croppedCover.value = null
    articles.value = []
    listLoaded.value = false
    if (ready.value && tab.value === 'articles') run(loadList)
  }
}, { immediate: true })

function allowLeave() {
  return (novelManager.value?.allowLeave() ?? true) &&
    (audioManager.value?.allowLeave() ?? true) &&
    (!dirty.value || window.confirm('还有未保存的编辑，确定离开吗？'))
}

function warnBeforeUnload(event) {
  if (dirty.value) {
    event.preventDefault()
    event.returnValue = ''
  }
}

onBeforeRouteLeave(() => !busy.value && allowLeave())
onMounted(() => {
  window.addEventListener('beforeunload', warnBeforeUnload)
  run(loadList)
})
onUnmounted(() => window.removeEventListener('beforeunload', warnBeforeUnload))

function openEditor(article) {
  draft.value = article
  croppedCover.value = null
  baseline.value = JSON.stringify(article)
  panel.value = 'editor'
  notice.value = ''
  error.value = ''
}

function edit(slug) {
  return run(async () => {
    const article = await adminRequest(
      '/admin/articles/' + encodeURIComponent(slug),
    )
    article.text = article.paragraphs.join('\n\n')
    delete article.paragraphs
    openEditor(article)
  })
}

function back() {
  if (!allowLeave()) return
  draft.value = null
  croppedCover.value = null
  panel.value = 'list'
  run(loadList)
}

function changeVisibility(visible) {
  return run(async () => {
    const article = draft.value
    await setVisibility('/admin/articles/' + encodeURIComponent(article.slug), article, visible)
    if (article.revision !== null) {
      baseline.value = JSON.stringify({ ...JSON.parse(baseline.value), visible: article.visible })
    }
  })
}

function save(action) {
  return run(async () => {
    const { slug, revision, title, category, summary, text } = draft.value
    const paragraphs = text
      .split(/\n\s*\n/)
      .map((p) => p.trim())
      .filter(Boolean)
    if (!title.trim() || !category.trim()) throw new Error('请填写标题和分类')
    if (action === 'publish' && !paragraphs.length)
      throw new Error('发布前请填写正文')
    let cover = draft.value.cover
    if (croppedCover.value) {
      const uploaded = await adminRequest('/admin/media/covers', 'POST', croppedCover.value)
      cover = uploaded.cover
    }
    const saved = await adminRequest(
      '/admin/articles/' + encodeURIComponent(slug),
      'PUT',
      { revision, title, category, summary, cover, paragraphs, action,
        initial_visible: revision === null ? draft.value.visible : undefined },
    )
    draft.value.cover = cover
    croppedCover.value = null
    draft.value.revision = saved.revision
    draft.value.state =
      action === 'publish'
        ? 'published'
        : draft.value.state === 'draft'
          ? 'draft'
          : 'pending'
    baseline.value = JSON.stringify(draft.value)
    notice.value = action === 'publish' ? '文章已发布' : '草稿已保存'
  })
}

</script>

<template>
  <div class="admin-area" :class="{ studio: panel === 'list' }" :aria-busy="busy">
    <p v-if="!ready" role="status">正在打开后台…</p>
    <template v-else>
      <p v-if="error" class="feedback invalid" role="alert">{{ error }}</p>
      <p v-if="notice" class="feedback" role="status">{{ notice }}</p>
      <template v-if="viewer && tabs.length">
        <div class="admin-heading">
          <div>
            <button
              v-if="panel !== 'list'"
              type="button"
              class="back-link"
              :disabled="busy"
              @click="back"
            >
              <ArrowLeft :size="15" />
              返回写作
            </button>
            <div class="collection-title">
              <h1 class="page-title">
                {{ panel === 'list' ? $route.meta.label : draft.revision === null ? '撰写文章' : '编辑文章' }}
              </h1>
              <span v-if="panel === 'list'" class="hand" lang="en">Studio</span>
            </div>
          </div>
          <div v-if="panel === 'list'" class="account-tools">
            <span>{{ viewer.username }} · {{ viewer.role }}</span>
          </div>
        </div>
        <div
          v-if="panel === 'list' && tabs.length"
          class="module-tabs"
          aria-label="后台功能"
        >
          <button
            v-for="t in tabs"
            :key="t.key"
            type="button"
            :aria-pressed="tab === t.key"
            :disabled="busy"
            @click="switchTab(t.key)"
          >
            <component :is="moduleIcons[t.key]" :size="18" />
            {{ t.label }}
          </button>
        </div>
        <AccessManager
          v-if="panel === 'list' && tab === 'access' && viewer.owner"
          :target="targetAccount"
          @denied="run(syncAccess)"
        />
        <Comments
          v-else-if="
            panel === 'list' && tab === 'comments' && can('comments.moderate')
          "
          moderation
          @manage="switchTab('access', $event)"
          @denied="run(syncAccess)"
        />
        <NovelManager
          v-else-if="panel === 'list' && tab === 'novels' && can('novels.edit')"
          ref="novelManager"
          :can-publish="can('novels.publish')"
          @denied="run(syncAccess)"
        />
        <AudioManager
          v-else-if="panel === 'list' && ['asmr', 'music'].includes(tab) && can(tab + '.edit')"
          :key="tab"
          :library="tab"
          ref="audioManager"
          :can-publish="can(tab + '.publish')"
          @denied="run(syncAccess)"
        />
        <section
          v-else-if="panel === 'list' && can('articles.edit')"
          class="paper"
        >
          <div class="list-head">
            <h2>
              全部文章
              <span v-if="listLoaded">{{ articles.length }}</span>
            </h2>
            <ElButton
              type="primary"
              :disabled="busy"
              @click="openEditor(newArticle())"
            >
              <Plus :size="16" />
              写文章
            </ElButton>
          </div>
          <div v-for="a in articles" :key="a.slug" class="visibility-row">
            <button
              class="article-row"
              :disabled="busy"
              @click="edit(a.slug)"
            >
              <span class="row-icon"><FilePenLine :size="20" /></span>
              <span class="row-info">
                <strong>{{ a.title }}</strong>
                <small>{{ a.category }} · {{ a.updated.slice(0, 10) }}</small>
              </span>
              <VisibilitySwitch :state="a.state" :visible="a.visible" />
              <ChevronRight :size="15" />
            </button>
          </div>
          <p v-if="listLoaded && !articles.length">
            还没有文章，可以开始写第一篇。
          </p>
          <ElButton v-if="!listLoaded && !busy" @click="run(loadList)">
            重新加载
          </ElButton>
        </section>
        <form v-else class="paper editor-form" @submit.prevent="save('draft')">
          <fieldset :disabled="busy">
            <div class="editor-status">
              <VisibilitySwitch :state="draft.state" :visible="draft.visible"
                :disabled="busy" :editable="can('articles.publish')" @change="changeVisibility" />
              <small v-if="dirty">有未保存的更改</small>
              <RouterLink
                v-if="draft.state !== 'draft' && draft.visible"
                class="more"
                :to="'/journal/' + draft.slug"
              >
                <BookOpen :size="14" />
                阅读已发布版本
              </RouterLink>
            </div>
            <label>
              标题
              <input
                v-model="draft.title"
                placeholder="文章标题"
                maxlength="160"
                required
              />
            </label>
            <label>
              分类
              <input v-model="draft.category" maxlength="40" required />
            </label>
            <label>
              摘要
              <textarea
                v-model="draft.summary"
                maxlength="500"
                rows="2"
              ></textarea>
            </label>
            <CoverPicker v-model="croppedCover" :cover="draft.cover" />
            <label>
              正文
              <textarea
                class="article-input"
                v-model="draft.text"
                rows="12"
                placeholder="开始写作，使用空行分段"
              ></textarea>
            </label>
            <div class="edit-actions">
              <ElButton native-type="submit" :disabled="busy">
                保存草稿
              </ElButton>
              <ElButton
                type="primary"
                :disabled="busy"
                v-if="can('articles.publish')"
                @click="save('publish')"
              >
                {{ draft.state === 'draft' ? '发布文章' : '发布更新' }}
              </ElButton>
            </div>
          </fieldset>
        </form>
      </template>
    </template>
  </div>
</template>

<style src="../admin.css"></style>
