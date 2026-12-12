<script setup>
import { ElButton, ElSkeleton } from 'element-plus'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/skeleton/style/css'
defineProps({ error: String, label: { type: String, default: '正在加载手记' } })
defineEmits(['retry'])
</script>
<template>
  <div v-if="error" class="state" role="alert">
    {{ error }}
    <ElButton @click="$emit('retry')">重试</ElButton>
  </div>
  <ElSkeleton v-else :rows="3" animated :aria-label="label" />
</template>
