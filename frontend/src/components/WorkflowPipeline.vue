<template>
  <div class="pipeline">
    <template v-for="(node, i) in nodes" :key="node.name">
      <div class="node-wrap">
        <div class="node" :class="status[node.name]">
          <span class="icon">{{ icon(status[node.name], node.icon) }}</span>
          <div class="role">{{ node.role }}</div>
          <div class="state">{{ stateText(status[node.name]) }}</div>
        </div>
      </div>
      <div v-if="i < nodes.length - 1" class="connector" :class="{ filled: isFilled(i) }">
        <span class="arrow">▶</span>
      </div>
    </template>
    <div v-if="revisionCount > 0" class="revision">已返工 {{ revisionCount }} 次（Reviewer → Writer）</div>
  </div>
</template>

<script setup>
const props = defineProps({
  status: { type: Object, required: true },
  revisionCount: { type: Number, default: 0 },
})

const nodes = [
  { name: 'planner', role: '规划', icon: '🧭' },
  { name: 'researcher', role: '调研', icon: '🔎' },
  { name: 'analyst', role: '分析', icon: '📊' },
  { name: 'writer', role: '撰写', icon: '✍️' },
  { name: 'reviewer', role: '审校', icon: '✅' },
]

const icon = (state, fallback) => (state === 'done' ? '✓' : fallback)
const stateText = (s) =>
  ({ waiting: '等待', active: '执行中', done: '完成' }[s] || '等待')

function isFilled(i) {
  const next = nodes[i + 1].name
  return ['active', 'done'].includes(props.status[next])
}
</script>

<style scoped>
.pipeline {
  display: flex;
  align-items: flex-start;
  gap: 0;
  overflow-x: auto;
  padding: 14px 4px 6px;
}
.node-wrap { flex: 0 0 auto; }
.node {
  width: 100px;
  border: 1.5px solid var(--border-strong);
  border-radius: 14px;
  padding: 13px 8px;
  text-align: center;
  background: rgba(255,255,255,.035);
  transition: all 0.3s;
}
.node .icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(255,255,255,.06);
  font-size: 18px;
  margin-bottom: 8px;
}
.node .role { font-size: 13px; font-weight: bold; color: var(--text); }
.node .state { font-size: 11px; color: var(--text-dim); margin-top: 3px; }

.node.active {
  border-color: var(--accent);
  background: linear-gradient(180deg, rgba(79,134,247,.18), rgba(123,108,245,.1));
  box-shadow: 0 0 0 4px rgba(91,140,255,.14);
}
.node.active .icon {
  background: linear-gradient(135deg, #4f86f7, #7b6cf5); color: #fff;
  animation: pulse 1.6s ease-in-out infinite;
}
.node.active .state { color: #9bbdff; font-weight: bold; }
@keyframes pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(91,140,255,.4); }
  50% { box-shadow: 0 0 0 8px rgba(91,140,255,0); }
}

.node.done { border-color: rgba(61,220,151,.4); background: rgba(61,220,151,.08); }
.node.done .icon { background: linear-gradient(135deg,#3ddc97,#22b573); color: #06281c; }
.node.done .state { color: var(--success); }

.connector {
  flex: 1 1 24px;
  min-width: 22px;
  height: 2px;
  background: var(--border-strong);
  margin: 34px 4px 0;
  position: relative;
  transition: background 0.3s;
}
.connector.filled { background: linear-gradient(to right, #4f86f7, #8a7bff); }
.connector .arrow {
  position: absolute;
  right: -4px;
  top: -9px;
  font-size: 9px;
  color: var(--text-dim);
}
.connector.filled .arrow { color: var(--accent); }
.revision {
  flex: 0 0 auto;
  align-self: center;
  margin-left: 12px;
  font-size: 11.5px;
  color: var(--warning);
  border: 1px solid rgba(251,191,36,.3);
  background: rgba(251,191,36,.12);
  border-radius: 13px;
  padding: 5px 12px;
  white-space: nowrap;
}
</style>
