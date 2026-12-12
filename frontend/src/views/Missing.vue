<script setup>
import { ArrowLeft } from 'lucide-vue-next'
</script>

<template>
  <section class="lost">
    <span class="hand">404</span>
    <h1 class="page-title">这一站没有页面</h1>
    <RouterLink class="primary-link" to="/"><ArrowLeft :size="17" />返回首页</RouterLink>
  </section>
</template>
