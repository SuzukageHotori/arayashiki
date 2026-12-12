<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowUpRight, Search, X } from 'lucide-vue-next'
import { useArticles } from '../lib/api'
import LoadState from './LoadState.vue'

defineEmits(['close'])
const route = useRoute()
const dialog = ref(null)
const query = ref('')
const { data, error, retry } = useArticles(() => '')
const results = computed(() => {
  const term = query.value.trim().toLowerCase()
  return data.value?.filter(item =>
    [item.title, item.category, item.summary].some(field => field.toLowerCase().includes(term)))
})
const resultLabel = computed(() => {
  if (!data.value?.length) return '还没有发布手记。'
  if (!query.value.trim()) return '全部手记'
  return results.value.length ? '找到 ' + results.value.length + ' 篇手记' : '没有找到相关手记，试试其他关键词。'
})
onMounted(() => dialog.value.showModal())
watch(() => route.fullPath, () => dialog.value.close())
</script>

<template>
  <dialog ref="dialog" class="journal-search" aria-label="搜索手记"
    @keydown.esc.prevent="dialog.close()" @close="$emit('close')" @click.self="dialog.close()">
    <div class="search-box">
      <Search :size="21" />
      <input v-model="query" type="search" autofocus aria-label="搜索手记" placeholder="搜索标题、分类或摘要" />
      <button class="icon-btn" aria-label="关闭搜索" @click="dialog.close()"><X :size="20" /></button>
    </div>
    <div class="search-results">
      <LoadState v-if="!data" :error="error" @retry="retry" />
      <template v-else>
        <p role="status">{{ resultLabel }}</p>
        <RouterLink v-for="item in results" :key="item.slug" :to="'/journal/' + item.slug" @click="dialog.close()">
          <img :src="item.cover" alt="" loading="lazy" />
          <span>{{ item.title }}<small>{{ item.category }} · {{ item.date }}</small></span>
          <ArrowUpRight :size="18" />
        </RouterLink>
      </template>
    </div>
  </dialog>
</template>
