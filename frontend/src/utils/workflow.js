export const ORDER = ['planner', 'researcher', 'analyst', 'writer', 'reviewer']

export function emptyStatus() {
  const o = {}
  ORDER.forEach((n) => (o[n] = 'waiting'))
  return o
}

// 由任务记录推导各节点状态（等待 / 执行中 / 完成）
export function deriveStatus(task) {
  const s = emptyStatus()
  if (!task) return s
  const done = new Set((task.steps || []).map((x) => x.agent))
  ORDER.forEach((n) => {
    if (done.has(n)) s[n] = 'done'
  })
  if (task.status === 'running' || task.status === 'failed') {
    const next = ORDER.find((n) => s[n] !== 'done')
    if (next) s[next] = 'active'
  }
  return s
}
