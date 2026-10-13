<template>
  <section class="card">
    <h2>可用工具</h2>
    <p class="hint">内置工具 + 通过 MCP 接入的外部工具，Agent 可按需调用。</p>
    <div class="tool-list">
      <div v-for="t in tools" :key="t.name" class="tool-item">
        <span class="tool-icon">{{ iconFor(t.name) }}</span>
        <div class="tool-body">
          <span class="tool-name">{{ t.name }}</span>
          <span class="tool-desc">{{ t.description }}</span>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { listTools } from '../api'

const tools = ref([])
const iconMap = {
  knowledge_search: '🔎', save_memory: '💾', recall_memory: '🧠',
  current_time: '🕐', calculate: '🧮',
  http_fetch: '🌐', date_calc: '📅', unit_convert: '📐',
  text_stats: '📊', gen_uuid: '🔑', random_number: '🎲',
}
const iconFor = (n) => iconMap[n] || '🔧'
onMounted(async () => { tools.value = await listTools() })
</script>

<style scoped>
.tool-list { display: flex; flex-direction: column; gap: 11px; }
.tool-item {
  display: flex; gap: 14px; align-items: center;
  border: 1px solid var(--border); border-radius: 13px;
  padding: 13px 16px; background: rgba(255,255,255,.035);
  transition: border-color 0.15s, background 0.15s, transform 0.15s;
}
.tool-item:hover { border-color: var(--border-strong); background: rgba(255,255,255,.06); transform: translateX(3px); }
.tool-icon {
  width: 40px; height: 40px; flex: 0 0 40px;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: 19px; border-radius: 11px;
  background: var(--accent-soft); border: 1px solid rgba(91,140,255,.22);
}
.tool-body { display: flex; flex-direction: column; gap: 4px; }
.tool-name {
  font-family: Consolas, ui-monospace, monospace;
  font-size: 13px; color: #9bbdff; font-weight: bold;
}
.tool-desc { font-size: 12.5px; color: var(--text-muted); line-height: 1.6; }
</style>
