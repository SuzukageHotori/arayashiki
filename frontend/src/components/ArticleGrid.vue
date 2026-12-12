<script setup>
import { ArrowUpRight, CalendarDays, Coffee, CodeXml, Leaf, NotebookPen } from 'lucide-vue-next'

defineProps({ articles: { type: Array, required: true }, recent: Boolean })
const categories = new Map([
  ['自然观察', Leaf],
  ['生活随笔', Coffee],
  ['技术笔记', CodeXml],
])
</script>

<template>
  <div class="article-grid">
    <RouterLink v-for="a in articles" :key="a.slug" class="note" :to="'/journal/' + a.slug">
      <div class="cover">
        <img :src="a.cover" alt="" loading="lazy" />
        <span><component :is="categories.get(a.category) || NotebookPen" :size="14" />{{ a.category }}</span>
      </div>
      <div class="note-body">
        <time :datetime="a.date"><CalendarDays :size="14" />{{ a.date.replaceAll('-', '.') }}</time>
        <component :is="recent ? 'h3' : 'h2'" class="note-title">
          {{ a.title }} <ArrowUpRight :size="20" />
        </component>
        <p v-if="a.summary">{{ a.summary }}</p>
      </div>
    </RouterLink>
  </div>
</template>
