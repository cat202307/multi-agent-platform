<template>
  <div>
    <!-- 提交目标 -->
    <section class="card">
      <h2>提交任务目标</h2>
      <p class="hint">描述一个需要多个 Agent 协作完成的目标，系统将自动规划、检索、分析、撰写并审校。</p>
      <textarea
        v-model="goal"
        rows="3"
        placeholder="例如：调研 RAG 中混合检索与重排序的最新方案，对比优缺点，生成一份技术调研报告。"
      ></textarea>
      <div class="actions">
        <span class="count">{{ goal.length }}/2000</span>
        <button class="btn-primary" :disabled="!goal.trim() || submitting" @click="submit">
          {{ submitting ? '提交中…' : '开始执行' }}
        </button>
      </div>
    </section>

    <!-- 执行与结果 -->
    <template v-if="task">
      <section class="card">
        <div class="task-meta">
          <span class="badge" :class="task.status">{{ statusText(task.status) }}</span>
          <span class="goal-text">{{ task.goal }}</span>
        </div>
        <WorkflowPipeline :status="nodeStatus" :revision-count="task.revision_count || 0" />
      </section>

      <!-- 人工审批 -->
      <section v-if="task.status === 'waiting_human'" class="card gate-card">
        <HumanGate :task="task" />
      </section>

      <section class="card">
        <h2>执行轨迹</h2>
        <StepTimeline :steps="task.steps || []" />
      </section>

      <section v-if="task.final_report && task.status !== 'waiting_human'" class="card">
        <h2>最终报告</h2>
        <ReportPanel
          :report="task.final_report"
          :score="task.review_score"
          :revision-count="task.revision_count || 0"
        />
      </section>

      <section v-if="task.status === 'failed'" class="card error-card">
        <span class="err-icon">⚠</span>任务失败：{{ task.error }}
      </section>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onBeforeUnmount } from 'vue'
import WorkflowPipeline from '../components/WorkflowPipeline.vue'
import StepTimeline from '../components/StepTimeline.vue'
import ReportPanel from '../components/ReportPanel.vue'
import HumanGate from '../components/HumanGate.vue'
import { createTask, streamUrl } from '../api'
import { deriveStatus } from '../utils/workflow'

const goal = ref('')
const task = ref(null)
const submitting = ref(false)
let es = null

const nodeStatus = computed(() => deriveStatus(task.value))
const statusText = (s) =>
  ({
    pending: '待执行',
    running: '执行中',
    waiting_human: '待人工审批',
    succeeded: '已完成',
    failed: '失败',
  }[s] || s)

function closeStream() {
  if (es) { es.close(); es = null }
}

async function submit() {
  submitting.value = true
  closeStream()
  try {
    const created = await createTask(goal.value.trim())
    task.value = created
    es = new EventSource(streamUrl(created.task_id))

    es.addEventListener('snapshot', (e) => {
      task.value = JSON.parse(e.data)
      if (['succeeded', 'failed'].includes(task.value.status)) closeStream()
    })
    es.addEventListener('progress', (e) => {
      const evt = JSON.parse(e.data)
      if (evt.type === 'step' && task.value) {
        task.value = {
          ...task.value,
          status: 'running',
          steps: [...(task.value.steps || []), evt.data],
        }
      }
    })
    es.onerror = () => { /* 终态由 snapshot 判定 */ }
  } finally {
    submitting.value = false
  }
}

onBeforeUnmount(closeStream)
</script>

<style scoped>
.actions { display: flex; justify-content: space-between; align-items: center; margin-top: 12px; }
.count { font-size: 12px; color: var(--text-dim); }
.task-meta { display: flex; align-items: center; gap: 13px; margin-bottom: 14px; }
.goal-text { font-size: 13px; color: var(--text-muted); line-height: 1.6; }
.error-card {
  display: flex; align-items: center; gap: 10px;
  color: var(--danger); font-size: 13px;
  background: rgba(251,113,133,.1); border-color: rgba(251,113,133,.28);
}
.err-icon { font-size: 16px; }
.gate-card {
  border-color: rgba(251,191,36,.35);
  box-shadow: 0 18px 50px rgba(0,0,0,.4), 0 0 0 1px rgba(251,191,36,.08);
}
</style>
