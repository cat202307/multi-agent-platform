<template>
  <section class="card">
    <h2>专职 Agent 团队</h2>
    <p class="hint">每个 Agent 有明确职责，由 Planner 统一编排，Reviewer 把关质量。</p>
    <div class="grid-cards">
      <div v-for="(a, i) in agents" :key="a.name" class="agent-item">
        <div class="agent-top">
          <span class="agent-avatar" :style="{ background: grads[i % grads.length] }">
            {{ icons[a.name] || '🤖' }}
          </span>
          <span class="agent-name">{{ a.name }}</span>
        </div>
        <div class="agent-role">{{ a.role }}</div>
        <div class="agent-desc">{{ a.description }}</div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { listAgents } from '../api'

const agents = ref([])
const icons = {
  planner: '🧭', researcher: '🔎', analyst: '📊', writer: '✍️', reviewer: '✅',
}
const grads = [
  'linear-gradient(135deg,#3a93d4,#1f6391)',
  'linear-gradient(135deg,#48b085,#1e8461)',
  'linear-gradient(135deg,#e0913f,#c0692a)',
  'linear-gradient(135deg,#8a7fd6,#5b4fb0)',
  'linear-gradient(135deg,#e06a8a,#c04468)',
]
onMounted(async () => { agents.value = await listAgents() })
</script>

<style scoped>
.agent-item {
  border: 1px solid var(--border);
  border-radius: 15px;
  padding: 17px;
  background: linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.02));
  transition: transform 0.18s, box-shadow 0.18s, border-color 0.18s;
}
.agent-item:hover {
  transform: translateY(-3px);
  box-shadow: 0 20px 40px -20px rgba(91,140,255,.5);
  border-color: var(--border-strong);
}
.agent-top { display: flex; align-items: center; gap: 11px; margin-bottom: 13px; }
.agent-avatar {
  width: 44px; height: 44px; flex: 0 0 44px;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: 21px; border-radius: 13px;
  box-shadow: 0 8px 18px -6px rgba(0,0,0,.6), inset 0 1px 0 rgba(255,255,255,.25);
}
.agent-name {
  font-family: Consolas, ui-monospace, monospace;
  font-size: 12px; color: #9bbdff;
  background: var(--accent-soft); border: 1px solid rgba(91,140,255,.25);
  border-radius: 7px; padding: 3px 10px;
}
.agent-role { font-size: 14.5px; font-weight: bold; color: var(--text); margin-bottom: 6px; }
.agent-desc { font-size: 12.5px; color: var(--text-muted); line-height: 1.75; }
</style>
