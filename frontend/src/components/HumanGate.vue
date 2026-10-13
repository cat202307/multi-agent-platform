<template>
  <div class="gate">
    <div class="gate-head">
      <span class="gate-icon">🛡️</span>
      <div>
        <div class="gate-title">
          {{ task.gate === 'plan' ? '计划审批' : '最终报告审批' }}
        </div>
        <div class="gate-sub">
          {{
            task.gate === 'plan'
              ? '请确认调研与撰写计划，批准后开始执行'
              : '报告已通过自动审校，请确认是否定稿'
          }}
        </div>
      </div>
      <span class="gate-wait">等待人工</span>
    </div>

    <!-- 计划内容 -->
    <div v-if="task.gate === 'plan'" class="plan-list">
      <div v-for="p in plan" :key="p.id" class="plan-item">
        <div class="plan-no">{{ p.id }}</div>
        <div class="plan-main">
          <div class="plan-title">
            {{ p.title }}
            <span class="plan-agent">{{ agentName(p.agent) }}</span>
          </div>
          <div class="plan-desc">{{ p.description }}</div>
        </div>
      </div>
    </div>

    <!-- 报告预览 -->
    <div v-else class="report-preview">
      <ReportPanel :report="draft" :score="score" />
    </div>

    <div class="feedback">
      <label class="feedback-label">修改意见（驳回时必填，批准时可留空）</label>
      <textarea
        v-model="feedback"
        class="feedback-input"
        rows="3"
        placeholder="例如：需要补充 XX 维度的对比 / 请调整结论…"
      ></textarea>
    </div>

    <div v-if="error" class="gate-error">{{ error }}</div>

    <div class="gate-actions">
      <button class="btn btn-ghost" :disabled="submitting" @click="submit(false)">
        驳回并要求修改
      </button>
      <button class="btn btn-primary" :disabled="submitting" @click="submit(true)">
        {{ submitting ? '提交中…' : '批准并继续' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { resumeTask } from '../api'
import ReportPanel from './ReportPanel.vue'

const props = defineProps({
  task: { type: Object, required: true },
})
const emit = defineEmits(['submitted'])

const AGENT_NAMES = {
  planner: '规划',
  researcher: '研究员',
  analyst: '分析师',
  writer: '撰写员',
  reviewer: '审校',
}
const agentName = (a) => AGENT_NAMES[a] || a

const payload = computed(() => props.task.gate_payload || {})
const plan = computed(() => payload.value.plan || [])
const draft = computed(() => payload.value.draft || '')
const score = computed(() =>
  payload.value.review_score != null ? Math.round(payload.value.review_score) : null
)

const feedback = ref('')
const submitting = ref(false)
const error = ref('')

async function submit(approved) {
  error.value = ''
  if (!approved && !feedback.value.trim()) {
    error.value = '驳回时请填写修改意见。'
    return
  }
  submitting.value = true
  try {
    await resumeTask(props.task.task_id, approved, feedback.value.trim())
    feedback.value = ''
    emit('submitted')
  } catch (e) {
    error.value = e?.response?.data?.detail || '提交失败，请重试。'
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.gate-head {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 18px;
}
.gate-icon {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  display: grid;
  place-items: center;
  font-size: 22px;
  background: linear-gradient(135deg, rgba(91, 140, 255, 0.22), rgba(123, 108, 245, 0.18));
  border: 1px solid rgba(91, 140, 255, 0.3);
}
.gate-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--text);
}
.gate-sub {
  font-size: 12.5px;
  color: var(--text-dim);
  margin-top: 2px;
}
.gate-wait {
  margin-left: auto;
  font-size: 12px;
  color: var(--warning);
  background: rgba(251, 191, 36, 0.12);
  border: 1px solid rgba(251, 191, 36, 0.3);
  border-radius: 12px;
  padding: 4px 12px;
  white-space: nowrap;
}

/* 计划列表 */
.plan-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 18px;
}
.plan-item {
  display: flex;
  gap: 13px;
  padding: 13px 15px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid var(--border);
}
.plan-no {
  flex: none;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  font-size: 13px;
  font-weight: 700;
  color: #dbe6ff;
  background: linear-gradient(135deg, rgba(91, 140, 255, 0.35), rgba(123, 108, 245, 0.3));
}
.plan-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text);
  display: flex;
  align-items: center;
  gap: 8px;
}
.plan-agent {
  font-size: 11px;
  font-weight: 500;
  color: var(--text-dim);
  background: rgba(255, 255, 255, 0.06);
  border-radius: 8px;
  padding: 1px 8px;
}
.plan-desc {
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.7;
  margin-top: 4px;
}

.report-preview {
  margin-bottom: 18px;
}

/* 反馈 */
.feedback {
  margin-bottom: 14px;
}
.feedback-label {
  display: block;
  font-size: 12.5px;
  color: var(--text-muted);
  margin-bottom: 7px;
}
.feedback-input {
  width: 100%;
  box-sizing: border-box;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid var(--border);
  border-radius: 11px;
  padding: 11px 13px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.6;
  resize: vertical;
  font-family: inherit;
}
.feedback-input:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(91, 140, 255, 0.18);
}

.gate-error {
  color: #ff8d8d;
  font-size: 12.5px;
  margin-bottom: 12px;
}

.gate-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
