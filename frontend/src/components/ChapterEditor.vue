<script setup>
import { ref, watch } from 'vue'
import { Node } from '@tiptap/core'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import Image from '@tiptap/extension-image'
import { adminRequest } from '../lib/admin'
import { prepareNovelImage } from '../lib/novels'

const props = defineProps({ path: String, disabled: Boolean })
const emit = defineEmits(['uploading', 'denied'])
const content = defineModel({ type: Array, required: true })
const fileInput = ref(null)
const alt = ref('')
const error = ref('')
const uploading = ref(false)
const pageBreak = Node.create({
  name: 'pageBreak',
  group: 'block',
  atom: true,
  parseHTML: () => [{ tag: 'div[data-page-break]' }],
  renderHTML: () => ['div', { 'data-page-break': '', contenteditable: 'false' }, '分页标记'],
})
const illustration = Image.extend({
  parseHTML() {
    return [{
      tag: 'img[src]',
      getAttrs: (element) => {
        const source = element.getAttribute('src')
        return source.startsWith('/api/v1' + props.path + '/images/') ? null : false
      },
    }]
  },
})

const editor = useEditor({
  content: { type: 'doc', content: content.value },
  extensions: [
    StarterKit.configure({
      heading: { levels: [2, 3] },
      blockquote: false, bulletList: false, orderedList: false, listItem: false,
      listKeymap: false, codeBlock: false, code: false, link: false, horizontalRule: false,
    }),
    pageBreak,
    illustration,
  ],
  editorProps: {
    attributes: { 'aria-label': '章节正文', role: 'textbox', 'aria-multiline': 'true' },
  },
  onUpdate: ({ editor }) => { content.value = editor.getJSON().content ?? [] },
})
watch([editor, () => props.disabled, uploading], () => {
  editor.value?.setEditable(!props.disabled && !uploading.value, false)
})

async function insertImage(event) {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file || !editor.value || uploading.value) return
  const position = editor.value.state.selection.from
  uploading.value = true
  emit('uploading', true)
  error.value = ''
  try {
    const jpeg = await prepareNovelImage(file)
    const { src } = await adminRequest(props.path + '/images', 'POST', jpeg)
    editor.value?.chain().focus().insertContentAt(position, {
      type: 'image', attrs: { src, alt: alt.value.trim() },
    }).run()
    alt.value = ''
  } catch (e) {
    error.value = e instanceof DOMException ? '无法读取这张图片' : e.message
    if ([401, 403].includes(e.status)) emit('denied')
  } finally {
    uploading.value = false
    emit('uploading', false)
  }
}
</script>

<template>
  <div class="chapter-editor">
    <div v-if="editor" class="editor-toolbar" aria-label="正文格式">
      <button type="button" @mousedown.prevent :aria-pressed="editor.isActive('bold')"
        @click="editor.chain().focus().toggleBold().run()">加粗</button>
      <button type="button" @mousedown.prevent :aria-pressed="editor.isActive('italic')"
        @click="editor.chain().focus().toggleItalic().run()">斜体</button>
      <button type="button" @mousedown.prevent :aria-pressed="editor.isActive('underline')"
        @click="editor.chain().focus().toggleUnderline().run()">下划线</button>
      <button type="button" @mousedown.prevent :aria-pressed="editor.isActive('strike')"
        @click="editor.chain().focus().toggleStrike().run()">删除线</button>
      <button type="button" @mousedown.prevent :aria-pressed="editor.isActive('heading', { level: 2 })"
        @click="editor.chain().focus().toggleHeading({ level: 2 }).run()">小标题</button>
      <button type="button" @mousedown.prevent
        @click="editor.chain().focus().insertContent({ type: 'pageBreak' }).run()">插入分页标记</button>
      <button type="button" @mousedown.prevent @click="fileInput.click()">
        {{ uploading ? '正在上传…' : '插入图片' }}
      </button>
      <input ref="fileInput" type="file" accept="image/*" hidden @change="insertImage" />
    </div>
    <label class="image-alt">插图说明（可选）
      <input v-model="alt" type="text" maxlength="300" placeholder="为下一张插图添加描述" />
    </label>
    <p v-if="error" class="feedback invalid" role="alert">{{ error }}</p>
    <EditorContent :editor="editor" />
  </div>
</template>

<style scoped>
.chapter-editor {
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--panel);
}
.editor-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px;
  background: var(--wash);
  border-radius: 9px 9px 0 0;
}
.editor-toolbar button {
  border: 1px solid var(--line);
  background: var(--panel);
  border-radius: 5px;
  padding: 5px 8px;
  font-size: 13px;
}
.editor-toolbar button[aria-pressed='true'] {
  background: var(--soft);
}
.image-alt {
  padding: 8px 12px;
}
.chapter-editor :deep(.tiptap) {
  min-height: 290px;
  padding: 14px;
  border-top: 1px solid var(--line);
  line-height: 1.75;
  overflow-wrap: anywhere;
}
.chapter-editor :deep(.tiptap:focus-visible) {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
.chapter-editor :deep(.tiptap > :first-child) {
  margin-top: 0;
}
.chapter-editor :deep(.tiptap img) {
  display: block;
  max-width: 100%;
  height: auto;
}
.chapter-editor :deep([data-page-break]) {
  border-top: 1px dashed var(--muted);
  color: var(--accent);
  font-size: 13px;
  text-align: center;
  padding: 5px;
}
.chapter-editor :deep(.ProseMirror-selectednode) {
  outline: 2px solid var(--accent);
}
</style>
