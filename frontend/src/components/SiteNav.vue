<script setup>
import { computed } from 'vue'
import { sections } from '../sections'
import { canView } from '../lib/session'

defineEmits(['navigate'])
const visibleSections = computed(() => sections.filter((section) => canView(section.permission)))
</script>

<template>
  <nav class="site-nav" aria-label="主导航">
    <RouterLink
      v-for="s in visibleSections"
      :key="s.path"
      :to="s.path"
      :class="{ current: $route.path === s.path || $route.path.startsWith(s.path + '/') }"
      @click="$emit('navigate')"
    >
      <component :is="s.icon" :size="19" />
      {{ s.label }}
      <svg class="wave" aria-hidden="true" viewBox="0 0 38 7">
        <path d="M1 4Q5 0 10 3.5T19 3.5T28 3.5T37 3.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
      </svg>
    </RouterLink>
  </nav>
</template>
