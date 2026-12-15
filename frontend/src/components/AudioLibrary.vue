<script setup>
import { computed, inject, nextTick, ref, watch } from 'vue'
import { ArrowLeft, ChevronLeft, ChevronRight, Disc3, Headphones, Pause, Play, X } from 'lucide-vue-next'
import { useRoute } from 'vue-router'
import AudioPlayer from './AudioPlayer.vue'
import LoadState from './LoadState.vue'
import { adminRequest } from '../lib/admin'
import { audioLabels, audioPlaybackKey, fileUrl } from '../lib/audio'

const props = defineProps({ library: { type: String, required: true } })
const labels = audioLabels[props.library]
const root = '/' + props.library
const route = useRoute()
const works = ref(null)
const work = ref(null)
const filter = ref('')
const actorFilter = ref('')
const tags = computed(() => [...new Set((works.value ?? []).flatMap((item) => item.tags))])
const actors = computed(() => [...new Set((works.value ?? []).flatMap(item => item.voice_actors ?? []))])
const entries = computed(() => (works.value ?? []).filter(item =>
  (!filter.value || item.tags.includes(filter.value)) && (!actorFilter.value || item.voice_actors?.includes(actorFilter.value))))
const error = ref('')
const version = ref(0)
const { current, inlinePlayer, isCurrentWork, load, playing } = inject(audioPlaybackKey)
const inline = computed(() => isCurrentWork(props.library, work.value?.id))
const selection = computed(() => inline.value ? current.value.track.id : null)
const lightbox = ref(null)
const picture = ref(null)
const previewImage = computed(() => {
  if (!work.value || picture.value === null) return null
  if (picture.value === 'cover') return { file: work.value.cover, alt: work.value.title + '的封面' }
  return work.value.gallery[picture.value]
})

watch([() => route.params.workId, version], async ([id], _, cleanup) => {
  let current = true
  cleanup(() => { current = false })
  works.value = work.value = null
  error.value = filter.value = actorFilter.value = ''
  picture.value = null
  try {
    const result = await adminRequest(root + (id ? '/' + id : ''))
    if (!current) return
    if (id) work.value = result
    else works.value = result
  } catch (e) {
    if (current) error.value = e.message || '暂时无法打开' + labels.name
  }
}, { immediate: true })

async function showPicture(selection) {
  picture.value = selection
  await nextTick()
  lightbox.value?.showModal()
}
function movePicture(delta) {
  if (typeof picture.value !== 'number') return
  picture.value = (picture.value + delta + work.value.gallery.length) % work.value.gallery.length
}
</script>

<template>
  <div class="asmr-library" :class="{ 'music-library': library === 'music' }">
    <template v-if="work">
      <RouterLink :to="root" class="more"><ArrowLeft :size="16" /> {{ labels.collection }}</RouterLink>
      <div class="asmr-hero">
        <button v-if="work.cover && library === 'asmr'" type="button" class="asmr-cover-zoom"
          aria-label="放大查看封面" aria-haspopup="dialog" @click="showPicture('cover')">
          <img :src="fileUrl(library, work.id, work.cover)" :alt="work.title + '的封面'" />
        </button>
        <img v-else-if="work.cover" :src="fileUrl(library, work.id, work.cover)" :alt="work.title + '的封面'" />
        <div v-else class="asmr-cover-placeholder"><component :is="library === 'music' ? Disc3 : Headphones" :size="54" /></div>
        <div class="work-meta">
          <span class="hand" lang="en">{{ library === 'music' ? 'Music' : 'ASMR' }}</span>
          <h1 class="page-title">{{ work.title }}</h1>
          <p v-if="work.artist">{{ work.artist }}</p>
          <p v-if="work.voice_actors?.length">声优：{{ work.voice_actors.join('，') }}</p>
          <p v-if="work.rj_code">DLSITE 号：{{ work.rj_code }}</p>
          <p v-if="work.summary">{{ work.summary }}</p>
          <div v-if="work.tags.length" class="content-tags">
            <span v-for="tag in work.tags" :key="tag">{{ tag }}</span>
          </div>
        </div>
      </div>
      <AudioPlayer v-if="inline" ref="inlinePlayer" />
      <div v-else class="asmr-player asmr-now">
        <Headphones :size="20" aria-hidden="true" /><strong>选择{{ labels.track }}开始播放</strong>
      </div>
      <section class="asmr-folders" :aria-label="labels.track + '目录'">
        <h2>{{ labels.track }} <span class="hand" lang="en">Tracks</span></h2>
        <details v-for="(group, i) in work.folders" :key="group.id" :open="i === 0 || undefined">
          <summary>{{ group.title }} <small>{{ group.tracks.length }} 轨</small></summary>
          <button v-for="item in group.tracks" :key="item.id" type="button" class="asmr-track"
            :aria-current="selection === item.id ? 'true' : undefined" @click="load(library, work, group, item)">
            <Pause v-if="selection === item.id && playing" :size="16" aria-hidden="true" />
            <Play v-else :size="16" aria-hidden="true" />
            {{ item.title }}
          </button>
          <p v-if="!group.tracks.length" class="state">暂无{{ labels.track }}。</p>
        </details>
      </section>
      <section v-if="work.gallery.length" class="asmr-gallery">
        <h2>{{ labels.gallery }}</h2>
        <div class="asmr-pictures">
          <button v-for="(item, i) in work.gallery" :key="i" type="button"
            :aria-label="item.alt || '查看图片 ' + (i + 1)" @click="showPicture(i)">
            <img loading="lazy" :src="fileUrl(library, work.id, item.file)" :alt="item.alt" />
          </button>
        </div>
      </section>
      <dialog v-if="previewImage" ref="lightbox" class="asmr-lightbox" :aria-label="picture === 'cover' ? '封面大图' : '画廊大图'"
        @close="picture = null" @click.self="lightbox.close()"
        @keydown.left.prevent="movePicture(-1)" @keydown.right.prevent="movePicture(1)">
        <div>
          <button type="button" class="asmr-close" aria-label="关闭大图" autofocus @click="lightbox.close()"><X :size="21" /></button>
          <img :src="fileUrl(library, work.id, previewImage.file)" :alt="previewImage.alt" />
          <footer v-if="picture !== 'cover' && work.gallery.length > 1">
            <button type="button" aria-label="上一张" @click="movePicture(-1)"><ChevronLeft :size="20" /></button>
            <span>{{ picture + 1 }} / {{ work.gallery.length }}</span>
            <button type="button" aria-label="下一张" @click="movePicture(1)"><ChevronRight :size="20" /></button>
          </footer>
        </div>
      </dialog>
    </template>
    <template v-else>
      <div class="collection-title">
        <h1 class="page-title">{{ route.meta.label }}</h1>
        <span class="hand" lang="en">{{ library === 'music' ? 'Music' : 'Sound Library' }}</span>
      </div>
      <div v-if="tags.length" class="filters" aria-label="按标签筛选">
        <button v-for="tag in ['', ...tags]" :key="tag" type="button"
          :aria-pressed="tag === filter" @click="filter = tag">{{ tag || '全部' }}</button>
      </div>
      <div v-if="actors.length" class="filters" aria-label="按声优筛选">
        <button v-for="actor in ['', ...actors]" :key="actor" type="button"
          :aria-pressed="actor === actorFilter" @click="actorFilter = actor">{{ actor || '全部声优' }}</button>
      </div>
      <div v-if="entries.length" class="asmr-catalog">
        <RouterLink v-for="item in entries" :key="item.id" :to="root + '/' + item.id">
          <img v-if="item.cover" loading="lazy" :src="fileUrl(library, item.id, item.cover)" alt="" />
          <div v-else class="asmr-cover-placeholder"><component :is="library === 'music' ? Disc3 : Headphones" :size="28" /></div>
          <strong>{{ item.title }}</strong>
          <p v-if="item.artist">{{ item.artist }}</p>
          <p v-if="item.voice_actors?.length">声优：{{ item.voice_actors.join('，') }}</p>
          <p v-if="item.rj_code">DLSITE 号：{{ item.rj_code }}</p>
          <p v-if="item.summary">{{ item.summary }}</p>
          <div v-if="item.tags.length" class="content-tags">
            <span v-for="tag in item.tags" :key="tag">{{ tag }}</span>
          </div>
        </RouterLink>
      </div>
      <p v-else-if="works?.length" class="state">没有符合筛选条件的{{ labels.name }}。</p>
      <p v-else-if="works" class="state">暂无已发布的{{ labels.name }}。</p>
      <LoadState v-else :error="error" :label="'正在加载' + labels.name" @retry="version++" />
    </template>
  </div>
</template>

<style src="../asmr.css"></style>
