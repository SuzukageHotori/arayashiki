<script setup>
import { states } from '../lib/admin'

defineProps({ state: String, visible: Boolean, disabled: Boolean, editable: Boolean })
defineEmits(['change'])
</script>

<template>
  <span class="status-pair">
    <span class="badge" :class="state">{{ states[state] }}</span>
    <span class="badge" :class="visible ? 'visible' : 'concealed'">{{ visible ? '显示' : '隐藏' }}</span>
    <button v-if="editable" type="button" class="visibility-action" :disabled="disabled"
      @click="$emit('change', !visible)">{{ visible ? '设为隐藏' : '设为显示' }}</button>
  </span>
</template>

<style scoped>
.visibility-action {
  margin-left: 4px;
  padding: 5px 10px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--panel);
  color: var(--accent);
  font: inherit;
  font-size: 13px;
}
.visibility-action:hover:enabled {
  background: var(--wash);
}
</style>
