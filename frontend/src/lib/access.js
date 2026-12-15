export const sections = {
  articles: '手记', novels: '小说', asmr: 'ASMR', music: '音乐', comments: '评论',
}
export const actions = { view: '查看', edit: '编辑', publish: '发布', moderate: '审核' }

export function describePermissions(role) {
  if (!role) return '角色已不存在，请重新选择'
  return role.permissions.map((permission) => {
    const [section, action] = permission.split('.')
    return actions[action] + sections[section]
  }).join('、') || '可登录和评论，无栏目权限'
}

export function formatTime(value) {
  if (!value) return '暂无记录'
  return new Date(value).toLocaleString('zh-CN', { dateStyle: 'short', timeStyle: 'short', hour12: false })
}
