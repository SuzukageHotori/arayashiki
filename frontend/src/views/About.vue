<script setup>
import { ArrowRight } from 'lucide-vue-next'
</script>

<template>
  <article class="postcard">
    <div class="postcard-art" role="img" aria-label="沿海岸行驶的列车"></div>
    <div class="postcard-copy">
      <div class="eyebrow" lang="en">About</div>
      <h1 class="page-title">关于这里</h1>
      <p>你好，欢迎来到海风手记。</p>
      <p>这里是 Arayashiki 的个人空间。我把山间散步时的发现、生活里的小事，还有写代码时记下的心得，收在这本手记里。</p>
      <p>你可以顺着日期往回翻，也可以挑一个感兴趣的主题，慢慢读。</p>
      <RouterLink class="more" to="/journal">浏览手记 <ArrowRight :size="17" /></RouterLink>
      <span class="hand">Arayashiki</span>
    </div>
  </article>
</template>
