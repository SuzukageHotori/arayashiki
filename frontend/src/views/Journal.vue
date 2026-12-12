<script setup>
import { computed, ref } from 'vue'
import { useArticles } from '../lib/api'
import ArticleGrid from '../components/ArticleGrid.vue'
import LoadState from '../components/LoadState.vue'

const { data, error, retry } = useArticles(() => '')
const category = ref('')
const categories = computed(() => [...new Set(data.value?.map(a => a.category))])
const matches = computed(() => data.value?.filter(a => !category.value || a.category === category.value))
</script>
<template>
  <div class="collection-title">
    <h1 class="page-title">全部手记</h1>
    <span class="hand" lang="en">Journal</span>
  </div>
  <template v-if="data">
    <div class="filters" aria-label="手记分类">
      <button v-for="c in ['', ...categories]" :key="c" :aria-pressed="category === c" @click="category = c">
        {{ c || '全部' }}
      </button>
      <span class="total" aria-live="polite">{{ matches.length }} 篇</span>
    </div>
    <ArticleGrid v-if="matches.length" :articles="matches" />
    <p v-else class="state">还没有发布手记。</p>
  </template>
  <LoadState v-else :error="error" @retry="retry" />
</template>
