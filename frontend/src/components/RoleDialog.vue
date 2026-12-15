<script setup>
import { computed, ref } from 'vue'
import { ElButton } from 'element-plus'
import { actions, sections, describePermissions } from '../lib/access'

const props = defineProps({ role: Object, copy: Boolean, latest: Object, counts: Map })
const emit = defineEmits(['save', 'cancel', 'review'])
const editing = Boolean(props.role && !props.copy)
const name = ref(props.copy ? '' : props.role?.name || '')
const permissions = ref([...(props.role?.permissions || [])])
const revision = ref(props.role?.revision)
const conflict = computed(() => editing && revision.value !== props.latest?.revision)
const count = computed(() => editing ? props.counts.get(props.latest?.name) || 0 : 0)
const deleting = ref(false)
const available = {
  articles: ['edit', 'publish'], comments: ['moderate'],
  novels: ['view', 'edit', 'publish'], asmr: ['view', 'edit', 'publish'], music: ['view', 'edit', 'publish'],
}
function toggle(section, action, on) {
  const values = new Set(permissions.value)
  const key = section + '.' + action
  if (on) values.add(key)
  else values.delete(key)
  if (on && action === 'publish') values.add(section + '.edit')
  if (!on && action === 'edit') values.delete(section + '.publish')
  permissions.value = [...values]
}
function resolve(reload) {
  if (reload) {
    name.value = props.latest.name
    permissions.value = [...props.latest.permissions]
  }
  revision.value = props.latest.revision
  emit('review')
  deleting.value = false
}
function submit() {
  if (conflict.value || (deleting.value && count.value)) return
  const body = editing ? { id: props.role.id, revision: revision.value } : {}
  if (!deleting.value) Object.assign(body, { name: name.value, permissions: permissions.value })
  emit('save', {
    path: '/roles', method: deleting.value ? 'DELETE' : editing ? 'PUT' : 'POST',
    body, message: deleting.value ? '角色已删除' : '角色已保存',
  })
}
</script>

<template>
  <form class="access-form" @submit.prevent="submit">
    <template v-if="!deleting">
      <label>角色名称
        <input v-model.trim="name" autofocus maxlength="40" required :placeholder="copy ? '输入新角色名称' : ''" />
      </label>
      <table class="permissions">
        <thead><tr>
          <th>栏目</th><th v-for="label in actions" :key="label">{{ label }}</th>
        </tr></thead>
        <tbody>
          <tr v-for="(sectionLabel, section) in sections" :key="section">
            <th scope="row">{{ sectionLabel }}</th>
            <td v-for="(label, action) in actions" :key="action">
              <input v-if="available[section].includes(action)" type="checkbox"
                :aria-label="label + sectionLabel" :checked="permissions.includes(section + '.' + action)"
                @change="toggle(section, action, $event.target.checked)" />
              <span v-else>{{ action === 'view' ? '公开' : '—' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <small>发布需同时拥有编辑权限。查看权限控制前台栏目，登录用户均可评论。</small>
      <p v-if="editing" class="feedback">保存后将影响 {{ count }} 个关联账号。{{ count ? '移走所有关联账号后才能删除角色。' : '' }}</p>
    </template>
    <p v-else class="feedback invalid">确认删除「{{ latest?.name }}」？删除后无法恢复。</p>
    <div v-if="conflict" class="feedback invalid">
      <template v-if="latest">
        最新版本为「{{ latest.name }}」 · {{ describePermissions(latest) }}
        <div class="edit-actions">
          <button type="button" @click="resolve(true)">载入最新版本</button>
          <button type="button" @click="resolve(false)">已核对，保留输入</button>
        </div>
      </template>
      <template v-else>角色已被删除，请关闭后重新创建。</template>
    </div>
    <div class="edit-actions">
      <button v-if="editing && !deleting && !count && !conflict" type="button" class="dangerous"
        @click="deleting = true">删除角色</button>
      <ElButton @click="deleting ? deleting = false : emit('cancel')">取消</ElButton>
      <ElButton :type="deleting ? 'danger' : 'primary'" native-type="submit" :disabled="conflict || (deleting && count > 0)">
        {{ deleting ? '确认删除' : editing ? '保存角色' : '创建角色' }}
      </ElButton>
    </div>
  </form>
</template>
