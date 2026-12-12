export const audioPlaybackKey = Symbol('audioPlayback')

export const audioLabels = {
  asmr: { collection: '全部 ASMR', name: 'ASMR 作品', unit: '作品', folder: '文件夹', track: '音轨', lyrics: '字幕', gallery: '画廊' },
  music: { collection: '全部专辑', name: '专辑', unit: '专辑', folder: '碟片', track: '曲目', lyrics: '歌词', gallery: '专辑插图' },
}

export const fileUrl = (library, id, file, admin = false) =>
  '/api/v1' + (admin ? '/admin' : '') + '/' + library + '/' + id + '/files/' + file

export const extension = (name) => name.split('.').pop().toLowerCase()
export const stem = (name) => name.replace(/\.[^.]+$/, '')

export function uploadAudio(library, id, ext, file, onProgress, revision, storage) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const params = new URLSearchParams()
    if (revision != null) params.set('revision', revision)
    if (storage) params.set('storage', storage)
    const query = params.size ? '?' + params : ''
    xhr.open('POST', fileUrl(library, id, ext, true) + query)
    xhr.responseType = 'json'
    xhr.setRequestHeader('X-Journal-Request', '1')
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round(100 * event.loaded / event.total))
    }
    xhr.onload = () => {
      if (xhr.status === 200 && xhr.response?.file) {
        resolve(xhr.response.file)
      } else {
        const error = new Error(xhr.response?.detail || (xhr.status === 413 ? '文件超过允许大小' : '上传失败'))
        error.status = xhr.status
        reject(error)
      }
    }
    xhr.onerror = () => reject(new Error('网络连接中断'))
    xhr.send(file)
  })
}

export function parseLrc(input) {
  const offset = Number(input.match(/\[offset:\s*([+-]?\d+)\]/i)?.[1] ?? 0) / 1000
  const cues = []
  for (const line of input.split(/\r?\n/)) {
    const pattern = /\[(\d+):(\d{2})(?:[.:](\d+))?\]/g
    const content = line.replace(pattern, '').trim()
    for (const [, minutes, seconds, fraction] of line.matchAll(pattern)) {
      const start = Math.max(0, Number(minutes) * 60 + Number(seconds) + Number('0.' + (fraction ?? 0)) + offset)
      cues.push({ start, end: Infinity, text: content })
    }
  }
  cues.sort((a, b) => a.start - b.start)
  for (let i = 0; i < cues.length - 1; i++) cues[i].end = cues[i + 1].start
  return cues
}

export function timeLabel(seconds) {
  const value = Math.max(0, Math.floor(Number.isFinite(seconds) ? seconds : 0))
  return Math.floor(value / 60) + ':' + String(value % 60).padStart(2, '0')
}
