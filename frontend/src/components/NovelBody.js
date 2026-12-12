import { h } from 'vue'

const marks = { bold: 'strong', italic: 'em', underline: 'u', strike: 's' }
function inline(node) {
  if (node.type === 'hardBreak') return h('br')
  return (node.marks ?? []).reduce(
    (text, mark) => marks[mark.type] ? h(marks[mark.type], null, [text]) : text,
    node.text,
  )
}

export default function NovelBody({ blocks }) {
  return h('div', { class: 'novel-prose' }, blocks.map((block) => {
    if (block.type === 'image') {
      return h('figure', null, [h('img', {
        src: block.attrs.src,
        alt: block.attrs.alt ?? '',
        loading: 'lazy',
      })])
    }
    const tag = block.type === 'heading' ? (block.attrs.level === 2 ? 'h2' : 'h3') : 'p'
    return h(tag, null, block.content?.length ? block.content.map(inline) : [h('br')])
  }))
}
