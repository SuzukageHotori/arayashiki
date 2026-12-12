import { ref, watch } from 'vue'

export function useArticles(path) {
  const data = ref(null)
  const error = ref('')
  const version = ref(0)

  watch(
    [path, version],
    async ([url], _, onCleanup) => {
      const controller = new AbortController()
      onCleanup(() => controller.abort())
      data.value = null
      error.value = ''
      try {
        const response = await fetch('/api/v1/articles' + url, {
          signal: controller.signal,
        })
        if (!response.ok) {
          error.value =
            response.status === 404
              ? '这篇手记不存在'
              : '暂时无法读取手记，请稍后重试。'
          return
        }
        const result = await response.json()
        if (!controller.signal.aborted) data.value = result
      } catch {
        if (!controller.signal.aborted)
          error.value = '暂时无法读取手记，请稍后重试。'
      }
    },
    { immediate: true },
  )

  return { data, error, retry: () => version.value++ }
}
