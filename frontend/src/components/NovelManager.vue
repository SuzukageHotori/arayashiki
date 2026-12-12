<script setup>
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { ElButton } from 'element-plus'
import VisibilitySwitch from './VisibilitySwitch.vue'
import ChapterEditor from './ChapterEditor.vue'
import { adminRequest, setVisibility, states } from '../lib/admin'
import { novelId, parseTags, prepareNovelImage } from '../lib/novels'

defineProps({ canPublish: Boolean })
const emit = defineEmits(['denied'])
const books = ref(null)
const book = ref(null)
const coverFile = shallowRef(null)
const coverInput = ref(null)
const previewUrl = ref('')
watch(coverFile, (file, _, onCleanup) => {
  const url = file ? URL.createObjectURL(file) : ''
  previewUrl.value = url
  if (url) onCleanup(() => URL.revokeObjectURL(url))
})
const chapter = ref(null)
const busy = ref(false)
const uploading = ref(false)
const error = ref('')
const notice = ref('')
const baseline = ref('')
const root = '/admin/novels'
const bookPath = computed(() => root + '/' + book.value?.id)
const coverPreview = computed(() => previewUrl.value || (book.value?.cover
  ? '/api/v1' + bookPath.value + '/covers/' + book.value.cover : ''))
const chapterPath = computed(() => bookPath.value + '/chapters/' + chapter.value?.id)
function snapshot() {
  return JSON.stringify(chapter.value ?? (book.value && {
    title: book.value.title, summary: book.value.summary, tags: book.value.tags,
    cover: book.value.cover ?? null,
    order: book.value.chapters.map((item) => item.id),
  }))
}
const dirty = computed(() => Boolean(book.value) && (
  Boolean(coverFile.value) || snapshot() !== baseline.value ||
  (book.value.revision === null && !book.value.visible)
))

function allowLeave() {
  return !busy.value && !uploading.value && (!dirty.value || window.confirm('还有未保存的编辑，确定离开吗？'))
}
defineExpose({ allowLeave })
function beforeUnload(event) {
  if (dirty.value || uploading.value) event.preventDefault()
}

async function run(task) {
  if (busy.value || uploading.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    await task()
  } catch (e) {
    error.value = e instanceof TypeError ? '连接失败，请稍后重试' : e.message
    if ([401, 403].includes(e.status)) emit('denied')
  } finally {
    busy.value = false
  }
}
async function list() {
  books.value = await adminRequest(root)
  coverFile.value = null
  book.value = chapter.value = null
}
async function loadBook(id) {
  const result = await adminRequest(root + '/' + id)
  coverFile.value = null
  book.value = { ...result, tags: result.tags.join('，') }
  chapter.value = null
  baseline.value = snapshot()
}
function createBook() {
  coverFile.value = null
  book.value = { id: novelId(), title: '', summary: '', tags: '', state: 'draft', visible: true, revision: null, chapters: [] }
  baseline.value = snapshot()
  notice.value = error.value = ''
}
function selectCover(event) {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file) return
  return run(async () => {
    try {
      coverFile.value = await prepareNovelImage(file)
    } catch (e) {
      if (e instanceof DOMException) throw new Error('无法读取封面，请选择其他图片')
      throw e
    }
  })
}
function removeCover() {
  coverFile.value = null
  book.value.cover = null
}
function saveBook(action) {
  return run(async () => {
    const { title, summary, tags, revision } = book.value
    if (!title.trim()) throw new Error('请填写小说名称')
    let cover = book.value.cover ?? null
    if (coverFile.value) {
      const uploaded = await adminRequest(bookPath.value + '/covers', 'POST', coverFile.value)
      cover = uploaded.cover
    }
    const saved = await adminRequest(bookPath.value, 'PUT', {
      title, summary, cover, tags: parseTags(tags), revision, action,
      initial_visible: revision === null ? book.value.visible : undefined,
    })
    const savedTags = saved.tags.join('，')
    Object.assign(book.value, saved, { tags: savedTags })
    coverFile.value = null
    // Saving metadata leaves any local chapter reordering pending.
    baseline.value = JSON.stringify({ ...JSON.parse(baseline.value), title: saved.title, summary, tags: savedTags, cover })
    notice.value = action === 'publish' ? '书籍资料已发布' : '书籍资料已保存'
  })
}
function move(index, delta) {
  const chapters = book.value.chapters
  const other = index + delta
  const item = chapters[index]
  chapters[index] = chapters[other]
  chapters[other] = item
}
function saveOrder() {
  return run(async () => {
    const { revision, chapters } = book.value
    const saved = await adminRequest(bookPath.value + '/order', 'PUT', {
      revision, chapters: chapters.map((c) => c.id),
    })
    book.value.revision = saved.revision
    const previous = JSON.parse(baseline.value)
    baseline.value = JSON.stringify({ ...previous, order: chapters.map((c) => c.id) })
    notice.value = '章节顺序已保存'
  })
}
const orderChanged = computed(() => {
  if (!book.value || chapter.value || !baseline.value) return false
  return JSON.stringify(book.value.chapters.map((c) => c.id)) !== JSON.stringify(JSON.parse(baseline.value).order)
})
function beginChapter(info) {
  coverFile.value = null
  chapter.value = { ...info, tags: info.tags.join('，') }
  baseline.value = snapshot()
  notice.value = error.value = ''
}
function newChapter() {
  if (!allowLeave()) return
  beginChapter({ id: novelId(), title: '', tags: [], content: [], revision: null, state: 'draft' })
}
function openChapter(id) {
  if (!allowLeave()) return
  run(async () => beginChapter(await adminRequest(bookPath.value + '/chapters/' + id)))
}
function saveChapter(action) {
  return run(async () => {
    const { title, tags, content, revision } = chapter.value
    if (!title.trim()) throw new Error('请填写章节名称')
    const saved = await adminRequest(chapterPath.value, 'PUT', {
      title, tags: parseTags(tags), content, revision, action,
    })
    chapter.value.revision = saved.revision
    chapter.value.tags = parseTags(tags).join('，')
    chapter.value.state = action === 'publish' ? 'published'
      : chapter.value.state === 'draft' ? 'draft' : 'pending'
    baseline.value = snapshot()
    notice.value = action === 'publish' ? '章节已发布' : '章节草稿已保存'
  })
}
function back() {
  if (!allowLeave()) return
  if (chapter.value) run(() => loadBook(book.value.id))
  else run(list)
}
onMounted(() => {
  run(list)
  window.addEventListener('beforeunload', beforeUnload)
})
onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
</script>

<template>
  <section class="paper novel-manager" :aria-busy="busy || uploading">
    <p v-if="error" role="alert" class="feedback invalid">{{ error }}</p>
    <p v-if="notice" role="status" class="feedback">{{ notice }}</p>
    <button v-if="book" class="back-link" type="button" :disabled="busy || uploading" @click="back">
      {{ chapter ? '← 返回章节目录' : '← 返回全部小说' }}
    </button>
    <template v-if="chapter">
      <form @submit.prevent="saveChapter('draft')">
        <fieldset :disabled="busy || uploading">
          <div class="list-head"><h2>{{ chapter.revision === null ? '新建章节' : '编辑章节' }}</h2>
            <span class="badge" :class="chapter.state">{{ states[chapter.state] }}</span>
          </div>
          <label>章节名称 <input v-model="chapter.title" maxlength="160" required /></label>
          <label>章节标签 <input v-model="chapter.tags" placeholder="多个标签用逗号分隔" /></label>
          <ChapterEditor :key="chapter.id" v-model="chapter.content" :path="chapterPath"
            :disabled="busy" @uploading="uploading = $event" @denied="$emit('denied')" />
          <div class="edit-actions">
            <ElButton native-type="submit">保存草稿</ElButton>
            <ElButton v-if="canPublish" type="primary" @click="saveChapter('publish')">
              {{ chapter.state === 'draft' ? '发布章节' : '发布更新' }}
            </ElButton>
          </div>
        </fieldset>
      </form>
    </template>
    <template v-else-if="book">
      <form @submit.prevent="saveBook('draft')">
        <fieldset :disabled="busy">
          <div class="list-head">
            <h2>{{ book.revision === null ? '新建小说' : '书籍资料' }}</h2>
            <VisibilitySwitch :state="book.state" :visible="book.visible"
              :disabled="busy" :editable="canPublish"
              @change="run(() => setVisibility(bookPath, book, $event))" />
          </div>
          <label>小说名称 <input v-model="book.title" maxlength="160" required /></label>
          <fieldset class="book-cover-field">
            <legend>小说封面（可选）</legend>
            <img v-if="coverPreview" :src="coverPreview" alt="小说封面预览" />
            <div>
              <input ref="coverInput" type="file" accept="image/*" hidden @change="selectCover" />
              <ElButton @click="coverInput.click()">{{ coverPreview ? '更换封面' : '选择封面' }}</ElButton>
              <ElButton v-if="coverPreview" @click="removeCover">移除封面</ElButton>
            </div>
          </fieldset>
          <label>简介 <textarea v-model="book.summary" rows="3" maxlength="1000" /></label>
          <label>小说标签 <input v-model="book.tags" placeholder="多个标签用逗号分隔" /></label>
          <div class="edit-actions">
            <ElButton native-type="submit">保存书籍资料</ElButton>
            <ElButton v-if="canPublish && book.revision !== null" type="primary" @click="saveBook('publish')">
              发布书籍资料
            </ElButton>
          </div>
        </fieldset>
      </form>
      <div v-if="book.revision !== null" class="managed-chapters">
        <div class="list-head">
          <h2>章节目录</h2>
          <div class="edit-actions">
            <ElButton v-if="orderChanged" :disabled="busy" @click="saveOrder">保存顺序</ElButton>
            <ElButton type="primary" :disabled="busy" @click="newChapter">新建章节</ElButton>
          </div>
        </div>
        <div v-for="(item, index) in book.chapters" :key="item.id" class="managed-chapter">
          <button type="button" class="chapter-name" :disabled="busy" @click="openChapter(item.id)">
            {{ item.title }}
          </button>
          <span class="badge" :class="item.state">{{ states[item.state] }}</span>
          <div class="chapter-order">
            <button type="button" :disabled="busy || index === 0" :aria-label="'上移 ' + item.title" @click="move(index, -1)">↑</button>
            <button type="button" :disabled="busy || index === book.chapters.length - 1" :aria-label="'下移 ' + item.title" @click="move(index, 1)">↓</button>
          </div>
        </div>
        <p v-if="!book.chapters.length" class="state">还没有章节。</p>
      </div>
    </template>
    <template v-else>
      <div class="list-head">
        <h2>全部小说</h2>
        <ElButton type="primary" :disabled="busy" @click="createBook">新建小说</ElButton>
      </div>
      <div v-for="item in books" :key="item.id" class="visibility-row">
        <button type="button" class="article-row" :disabled="busy"
          @click="run(() => loadBook(item.id))">{{ item.title }}</button>
        <VisibilitySwitch :state="item.state" :visible="item.visible" />
      </div>
      <p v-if="books && !books.length" class="state">还没有小说。</p>
      <ElButton v-if="!books && !busy" @click="run(list)">重新加载</ElButton>
    </template>
  </section>
</template>

<style scoped>
.novel-manager fieldset {
  border: 0;
  padding: 0;
  margin: 0;
  min-width: 0;
  display: grid;
  gap: 14px;
}
.novel-manager .edit-actions {
  justify-content: flex-end;
}
.book-cover-field legend {
  margin-bottom: 8px;
  color: var(--text);
  font-size: 14px;
}
.book-cover-field img {
  display: block;
  width: auto;
  height: auto;
  max-width: min(100%, 360px);
  max-height: 190px;
  border-radius: 5px;
}
.managed-chapters {
  margin-top: 24px;
}
.managed-chapter {
  border-top: 1px solid var(--line);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 0;
}
.chapter-name {
  flex: 1 1 140px;
  text-align: left;
  overflow-wrap: anywhere;
  border: 0;
  background: transparent;
  padding: 6px;
}
.chapter-order {
  display: flex;
  gap: 6px;
}
.chapter-order button {
  min-width: 32px;
  padding: 4px;
  border: 1px solid var(--line);
  background: var(--panel);
  border-radius: 6px;
}
.chapter-order button:disabled {
  opacity: .45;
  cursor: default;
}
</style>
