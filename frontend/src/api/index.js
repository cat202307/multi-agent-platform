import axios from 'axios'

const client = axios.create({ baseURL: '/api' })

export const getApiKey = () => localStorage.getItem('map_api_key') || ''

// 请求拦截器：注入 X-API-Key
client.interceptors.request.use((config) => {
  const key = getApiKey()
  if (key) config.headers['X-API-Key'] = key
  return config
})

export const listAgents = () =>
  client.get('/agents').then((r) => r.data.data)

export const listTools = () =>
  client.get('/tools').then((r) => r.data.data)

export const listTasks = () =>
  client.get('/tasks').then((r) => r.data.data)

export const createTask = (goal) =>
  client.post('/tasks', { goal }).then((r) => r.data.data)

export const getTask = (taskId) =>
  client.get(`/tasks/${taskId}`).then((r) => r.data.data)

// 人工审批：approved=true 批准，false 驳回（需 feedback）
export const resumeTask = (taskId, approved, feedback = '') =>
  client
    .post(`/tasks/${taskId}/resume`, { approved, feedback })
    .then((r) => r.data)

// SSE 实时进度地址（EventSource 不能设置请求头，故用查询参数携带 key）
export const streamUrl = (taskId) => {
  const key = getApiKey()
  const base = `/api/tasks/${taskId}/stream`
  return key ? `${base}?api_key=${encodeURIComponent(key)}` : base
}
