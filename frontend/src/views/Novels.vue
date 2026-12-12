<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight, BookOpen, ChevronRight } from 'lucide-vue-next'
import { useRoute } from 'vue-router'
import NovelBody from '../components/NovelBody'
import { adminRequest } from '../lib/admin'
import { paginate } from '../lib/novels'

const route = useRoute()
const books = ref(null)
const book = ref(null)
const chapter = ref(null)
const coverShape = ref('')
const showCover = computed(() => book.value?.cover && !chapter.value && coverShape.value !== 'missing')
function measureCover(event) {
  const { naturalWidth, naturalHeight } = event.target
  coverShape.value = naturalWidth > naturalHeight * 1.25 ? 'wide' : 'upright'
}
const filter = ref('')
const error = ref('')
const retry = ref(0)
const page = ref(0)
const heading = ref(null)
const fonts = {
  serif: '"Songti SC", "Noto Serif CJK SC", SimSun, serif',
  sans: '"PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif',
  kai: 'KaiTi, "Kaiti SC", "Songti SC", serif',
}
function readSettings() {
  try {
    return JSON.parse(localStorage.getItem('novel-reading-settings')) || {}
  } catch {
    return {}
  }
}
const stored = readSettings()
const mode = ref(['auto', 'marked', 'none'].includes(stored.mode) ? stored.mode : 'auto')
const font = ref(Object.hasOwn(fonts, stored.font) ? stored.font : 'serif')
const size = ref([16, 18, 20, 22, 24, 26, 28, 30].includes(stored.size) ? stored.size : 20)
watch([mode, font, size], () => {
  try {
    localStorage.setItem('novel-reading-settings', JSON.stringify({
      mode: mode.value, font: font.value, size: size.value,
    }))
  } catch {}
})
watch(mode, () => { page.value = 0 })

const tags = computed(() => [...new Set((books.value ?? []).flatMap((item) => item.tags))])
const bookUrl = computed(() => '/novels/' + route.params.bookId)
const entries = computed(() => book.value?.chapters ?? (books.value ?? [])
  .filter((item) => !filter.value || item.tags.includes(filter.value)))
const pages = computed(() => paginate(chapter.value?.content ?? [], mode.value))
const chapterIndex = computed(() => book.value?.chapters.findIndex((c) => c.id === chapter.value?.id) ?? -1)
const previous = computed(() => book.value?.chapters[chapterIndex.value - 1])
const next = computed(() => chapterIndex.value < 0 ? null : book.value?.chapters[chapterIndex.value + 1])

watch(() => [route.params.bookId, route.params.chapterId, retry.value], async ([bookId, chapterId], _, cleanup) => {
  let current = true
  cleanup(() => { current = false })
  books.value = book.value = chapter.value = null
  coverShape.value = ''
  error.value = filter.value = ''
  page.value = 0
  try {
    if (!bookId) {
      const result = await adminRequest('/novels')
      if (current) books.value = result.novels
      return
    }
    const path = '/novels/' + encodeURIComponent(bookId)
    const results = await Promise.all([
      adminRequest(path),
      chapterId ? adminRequest(path + '/chapters/' + encodeURIComponent(chapterId)) : null,
    ])
    if (current) [book.value, chapter.value] = results
  } catch (e) {
    if (current) error.value = e.message || '暂时无法读取小说'
  }
}, { immediate: true })

async function turn(delta) {
  page.value += delta
  await nextTick()
  heading.value?.focus({ preventScroll: true })
  heading.value?.scrollIntoView({ block: 'start' })
}
</script>

<template>
  <div class="novel-library" :class="{ reading: chapter }">
    <RouterLink v-if="route.params.bookId" class="more" :to="chapter ? bookUrl : '/novels'">
      <ArrowLeft :size="16" /> {{ chapter ? '章节目录' : '全部小说' }}
    </RouterLink>
    <div v-else class="collection-title">
      <h1 class="page-title">{{ route.meta.label }}</h1>
      <span class="hand" lang="en">Bookshelf</span>
    </div>
    <div v-if="book" :class="{
      'book-intro': !chapter, 'chapter-title': chapter,
      'has-cover': showCover, 'wide-cover': coverShape === 'wide',
    }">
      <img v-if="showCover" class="book-jacket" :src="'/api/v1' + bookUrl + '/covers/' + book.cover"
        :alt="book.title + '的封面'" @load="measureCover" @error="coverShape = 'missing'" />
      <div>
        <p v-if="chapter" class="novel-kicker">{{ book.title }}</p>
        <h1 class="page-title" ref="heading" tabindex="-1">{{ chapter?.title || book.title }}</h1>
        <p v-if="book?.summary && !chapter" class="novel-summary">{{ book.summary }}</p>
        <div v-if="book?.tags.length && !chapter" class="content-tags">
          <span v-for="tag in book.tags" :key="tag">{{ tag }}</span>
        </div>
        <RouterLink v-if="!chapter && book.chapters.length" class="primary-link" :to="bookUrl + '/' + book.chapters[0].id">
          <BookOpen :size="17" /> 开始阅读
        </RouterLink>
      </div>
    </div>
    <p v-if="error" class="state" role="alert">
      {{ error }} <button type="button" @click="retry++">重试</button>
    </p>
    <template v-else-if="chapter">
      <div class="content-tags" v-if="chapter.tags.length">
        <span v-for="tag in chapter.tags" :key="tag">{{ tag }}</span>
      </div>
      <div class="reading-settings" aria-label="阅读设置">
        <label>分页方式
          <select v-model="mode" aria-label="分页方式">
            <option value="auto">自动分页</option>
            <option value="marked">按作者标记</option>
            <option value="none">不分页</option>
          </select>
        </label>
        <label>字体
          <select v-model="font" aria-label="字体">
            <option value="serif">宋体</option>
            <option value="sans">黑体</option>
            <option value="kai">楷体</option>
          </select>
        </label>
        <label>字号
          <select v-model.number="size" aria-label="字号">
            <option v-for="value in [16, 18, 20, 22, 24, 26, 28, 30]" :key="value" :value="value">{{ value }}</option>
          </select>
        </label>
      </div>
      <article class="reading-page" :style="{ fontSize: size + 'px', fontFamily: fonts[font] }">
        <NovelBody :blocks="pages[page] ?? []" />
      </article>
      <nav v-if="mode !== 'none'" class="reader-pagination" aria-label="章节内分页">
        <button type="button" :disabled="page === 0" @click="turn(-1)">上一页</button>
        <span aria-live="polite">{{ page + 1 }} / {{ Math.max(pages.length, 1) }}</span>
        <button type="button" :disabled="page + 1 >= pages.length" @click="turn(1)">下一页</button>
      </nav>
      <div class="reader-chapters">
        <RouterLink v-if="previous" class="more" :to="bookUrl + '/' + previous.id"><ArrowLeft :size="16" /> 上一章</RouterLink>
        <RouterLink v-if="next" class="more" :to="bookUrl + '/' + next.id">下一章 <ArrowRight :size="16" /></RouterLink>
      </div>
    </template>
    <template v-else-if="books || book">
      <h2 v-if="book" class="novel-section-title">章节目录 <small>{{ entries.length }} 章</small></h2>
      <div v-if="!book && tags.length" class="filters" aria-label="按标签筛选">
        <button v-for="tag in ['', ...tags]" :key="tag" type="button"
          :aria-pressed="tag === filter" @click="filter = tag">{{ tag || '全部' }}</button>
      </div>
      <div v-if="entries.length" class="novel-list">
        <RouterLink v-for="(item, index) in entries" :key="item.id" class="novel-item"
          :to="(book ? bookUrl : '/novels') + '/' + item.id">
          <span v-if="book" class="hand">{{ String(index + 1).padStart(2, '0') }}</span>
          <span v-else class="book-icon"><BookOpen :size="24" /></span>
          <div>
            <strong>{{ item.title }}</strong>
            <p v-if="item.summary">{{ item.summary }}</p>
            <div v-if="item.tags.length" class="content-tags">
              <span v-for="tag in item.tags" :key="tag">{{ tag }}</span>
            </div>
          </div>
          <ChevronRight :size="19" />
        </RouterLink>
      </div>
      <p v-else class="state">{{ filter ? '没有匹配的内容。' : '还没有已发布的小说。' }}</p>
    </template>
    <p v-else class="state" role="status">正在加载…</p>
  </div>
</template>

<style src="../novels.css"></style>
