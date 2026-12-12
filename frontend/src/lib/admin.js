export async function adminRequest(path, method = 'GET', body) {
  const file = body instanceof Blob
  const response = await fetch('/api/v1' + path, {
    method,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'Content-Type': file ? body.type : 'application/json',
      'X-Journal-Request': '1',
    },
    body: file ? body : JSON.stringify(body),
  })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    const error = new Error(
      typeof result.detail === 'string'
        ? result.detail
        : '请求未完成，请检查输入后重试',
    )
    error.status = response.status
    throw error
  }
  return result
}

export async function setVisibility(path, item, visible) {
  if (item.revision === null) {
    item.visible = visible
    return
  }
  const saved = await adminRequest(path + '/visibility', 'PUT', { visible })
  item.visible = saved.visible
}

export const states = {
  draft: '草稿',
  pending: '有未发布修改',
  published: '已发布',
}

export function newArticle() {
  const bytes = crypto.getRandomValues(new Uint8Array(12))
  const slug = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join(
    '',
  )
  return {
    slug,
    revision: null,
    state: 'draft',
    visible: true,
    title: '',
    category: '生活随笔',
    summary: '',
    cover: '/api/v1/media/mountain.jpg',
    text: '',
  }
}
