export const novelId = () => Array.from(
  crypto.getRandomValues(new Uint8Array(12)),
  (byte) => byte.toString(16).padStart(2, '0'),
).join('')

export function parseTags(input) {
  return [...new Set(input.split(/[,，、]/).map((tag) => tag.trim()).filter(Boolean))]
}

export function paginate(blocks, mode, target = 10_000) {
  if (mode === 'none') return [blocks.filter((block) => block.type !== 'pageBreak')]

  const pages = []
  let page = []
  let length = 0
  function finish() {
    if (page.length) pages.push(page)
    page = []
    length = 0
  }
  for (const block of blocks) {
    if (block.type === 'pageBreak') {
      if (mode === 'marked') finish()
      continue
    }
    const size = (block.content ?? []).reduce((total, node) =>
      total + Array.from((node.text ?? '').replace(/\s/g, '')).length, 0)
    if (mode === 'auto' && (size > target ||
        (length > 0 && size > 0 && length + size - target > target - length))) finish()
    page.push(block)
    length += size
    if (mode === 'auto' && length >= target) finish()
  }
  finish()
  return pages
}

export async function prepareNovelImage(file) {
  if (file.size > 25 * 1024 * 1024) throw new Error('原图不能超过 25 MB')
  const source = await createImageBitmap(file)
  const canvas = document.createElement('canvas')
  try {
    const scale = Math.min(1, 1800 / Math.max(source.width, source.height))
    canvas.width = Math.max(1, Math.round(source.width * scale))
    canvas.height = Math.max(1, Math.round(source.height * scale))
    const ctx = canvas.getContext('2d', { alpha: false })
    ctx.fillStyle = 'white'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(source, 0, 0, canvas.width, canvas.height)
    for (const quality of [0.88, 0.76, 0.6]) {
      const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality))
      if (jpeg?.size <= 1024 * 1024) return jpeg
    }
    throw new Error('处理后的图片超过 1 MB')
  } finally {
    source.close()
  }
}
