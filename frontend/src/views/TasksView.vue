<template>
  <div>
    <section class="card">
      <h2>任务历史</h2>
      <div v-if="!tasks.length" class="empty">暂无任务，去「新建任务」执行一个吧。</div>
      <table v-else class="data-table">
        <thead>
          <tr><th>任务目标</th><th>状态</th><th>评分</th><th>创建时间</th><th></th></tr>
        </thead>
        <tbody>
          <tr v-for="t in tasks" :key="t.task_id">
            <td class="goal-cell">{{ t.goal }}</td>
            <td><span class="badge" :class="t.status">{{ statusText(t.status) }}</span></td>
            <td class="score-cell">
              <span v-if="t.review_score != null" class="score-num">{{ t.review_score }}</span>
              <span v-else class="dash">-</span>
            </td>
            <td class="time-cell">{{ shortTime(t.created_at) }}</td>
            <td><button class="link-btn" @click="open(t)">查看 ›</button></td>
          </tr>
        </tbody>
      </table>
    </section>

    <template v-if="detail">
      <section class="card">
        <div class="detail-head">
          <h2>任务详情</h2>
          <button class="link-btn close" @click="closeDetail">✕ 关闭</button>
        </div>
        <WorkflowPipeline :status="nodeStatus" :revision-count="detail.revision_count || 0" />
      </section>
      <section v-if="detail.status === 'waiting_human'" class="card gate-card">
        <HumanGate :task="detail" @submitted="onResumed" />
      </section>
      <section class="card">
        <h2>执行轨迹</h2>
        <StepTimeline :steps="detail.steps || []" />
      </section>
      <section v-if="detail.final_report && detail.status !== 'waiting_human'" class="card">
        <h2>最终报告</h2>
        <ReportPanel
          :report="detail.final_report"
          :score="detail.review_score"
          :revision-count="detail.revision_count || 0"
        />
      </section>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import WorkflowPipeline from '../components/WorkflowPipeline.vue'
import StepTimeline from '../components/StepTimeline.vue'
import ReportPanel from '../components/ReportPanel.vue'
import HumanGate from '../components/HumanGate.vue'
import { listTasks, getTask, streamUrl } from '../api'
import { deriveStatus } from '../utils/workflow'

const tasks = ref([])
const detail = ref(null)
let es = null
const nodeStatus = computed(() => deriveStatus(detail.value))

const statusText = (s) =>
  ({
    pending: '待执行',
    running: '执行中',
    waiting_human: '待人工审批',
    succeeded: '已完成',
    failed: '失败',
  }[s] || s)
const shortTime = (t) => (t ? t.slice(0, 16).replace('T', ' ') : '')

function closeStream() {
  if (es) { es.close(); es = null }
}

async function refreshList() {
  tasks.value = await listTasks()
}

async function open(t) {
  closeStream()
  detail.value = await getTask(t.task_id)

  // 订阅 SSE：步骤、审批门状态、最终报告均实时推送（含跨审批门后的恢复执行）
  es = new EventSource(streamUrl(t.task_id))
  es.addEventListener('snapshot', (e) => {
    detail.value = JSON.parse(e.data)
    if (['succeeded', 'failed'].includes(detail.value.status)) {
      closeStream()
      refreshList()
    }
  })
  es.addEventListener('progress', (e) => {
    const evt = JSON.parse(e.data)
    if (evt.type === 'step' && detail.value) {
      detail.value = {
        ...detail.value,
        status: 'running',
        steps: [...(detail.value.steps || []), evt.data],
      }
    }
  })
  es.onerror = () => { /* 终态由 snapshot 判定；EventSource 会自动重连并补当前快照 */ }
}

function closeDetail() {
  closeStream()
  detail.value = null
  refreshList()
}

// 人工决定提交后兜底刷新；SSE 会继续推送后续进度与下一道门
async function onResumed() {
  if (detail.value) {
    await new Promise((r) => setTimeout(r, 800))
    detail.value = await getTask(detail.value.task_id)
  }
}

onMounted(refreshList)
onBeforeUnmount(closeStream)
</script>

<style scoped>
.empty { font-size: 12.5px; color: var(--text-dim); padding: 10px 0; }
.detail-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.detail-head h2 { margin-bottom: 0; }
.close { color: var(--text-dim); }
.goal-cell { color: var(--text); max-width: 380px; line-height: 1.7; }
.time-cell { color: var(--text-dim); white-space: nowrap; }
.score-cell { width: 60px; }
.score-num {
  display: inline-flex; align-items: center; justify-content: center;
  width: 31px; height: 31px; border-radius: 50%;
  background: var(--accent-soft); color: #9bbdff;
  border: 1px solid rgba(91,140,255,.25);
  font-weight: bold; font-size: 12.5px;
}
.dash { color: var(--text-dim); }
.gate-card {
  border-color: rgba(251,191,36,.35);
  box-shadow: 0 18px 50px rgba(0,0,0,.4), 0 0 0 1px rgba(251,191,36,.08);
}
</style>
