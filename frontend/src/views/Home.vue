<script setup>
import { ArrowRight, Feather } from 'lucide-vue-next'
import { useArticles } from '../lib/api'
import ArticleGrid from '../components/ArticleGrid.vue'
import LoadState from '../components/LoadState.vue'
import SeaSound from '../components/SeaSound.vue'

const { data, error, retry } = useArticles(() => '')
</script>

<template>
  <section class="hero" aria-labelledby="home-title">
    <div class="wrap hero-inner">
      <div class="hero-copy">
        <div class="eyebrow" lang="en">Seaside Journal</div>
        <h1 id="home-title">海风手记<span class="seal" aria-hidden="true">日常</span></h1>
        <p>记录生活、技术与沿途的风景。</p>
        <RouterLink to="/journal" class="primary-link">
          浏览手记 <ArrowRight :size="19" />
        </RouterLink>
      </div>
      <SeaSound />
    </div>
  </section>
  <section class="wrap recent" aria-labelledby="recent-title">
    <div class="section-top">
      <h2 id="recent-title"><Feather :size="25" />近期手记</h2>
      <span lang="en" class="hand">Recent Notes</span>
      <RouterLink class="more" to="/journal">查看全部 <ArrowRight :size="17" /></RouterLink>
    </div>
    <ArticleGrid v-if="data?.length" recent :articles="data.slice(0, 3)" />
    <p v-else-if="data" class="state">还没有发布手记。</p>
    <LoadState v-else :error="error" @retry="retry" />
  </section>
</template>
