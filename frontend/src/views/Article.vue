<script setup>
import { useRoute } from 'vue-router'
import { ArrowLeft } from 'lucide-vue-next'
import { useArticles } from '../lib/api'
import Comments from '../components/Comments.vue'
import LoadState from '../components/LoadState.vue'
const route = useRoute()
const { data, error, retry } = useArticles(
  () => '/' + encodeURIComponent(route.params.slug),
)
</script>
<template>
  <RouterLink class="more" to="/journal">
    <ArrowLeft :size="16" />
    返回手记
  </RouterLink>
  <article v-if="data" class="article">
    <div class="article-meta">{{ data.category }}<time :datetime="data.date">{{ data.date.replaceAll('-', '.') }}</time></div>
    <h1 class="page-title">{{ data.title }}</h1>
    <img :src="data.cover" alt="" />
    <p v-for="(p, i) in data.paragraphs" :key="i">{{ p }}</p>
  </article>
  <LoadState v-else :error="error" @retry="retry" />
  <Comments v-if="data" :key="data.slug" :slug="data.slug" />
</template>
