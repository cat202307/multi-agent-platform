<template>
  <div class="timeline">
    <div v-if="!steps.length" class="empty">等待 Agent 执行…</div>
    <div v-for="(s, i) in steps" :key="i" class="step">
      <div class="dot" :class="s.agent"></div>
      <div v-if="i < steps.length - 1" class="line"></div>
      <div class="body">
        <div class="head">
          <span class="agent" :class="s.agent">{{ role(s.agent) }}</span>
          <span class="title">{{ s.title }}</span>
          <span class="time">{{ shortTime(s.time) }}</span>
        </div>
        <div class="detail">{{ s.detail }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({ steps: { type: Array, default: () => [] } })

const ROLES = {
  planner: '规划', researcher: '调研', analyst: '分析', writer: '撰写', reviewer: '审校',
}
const role = (a) => ROLES[a] || a
const shortTime = (t) => (t ? t.slice(11, 19) : '')
</script>

<style scoped>
.timeline { padding: 4px 2px; }
.empty { font-size: 12.5px; color: var(--text-dim); padding: 12px 2px; }
.step { position: relative; padding-left: 30px; padding-bottom: 14px; }
.dot {
  position: absolute; left: 3px; top: 5px;
  width: 13px; height: 13px; border-radius: 50%;
  background: var(--accent);
  border: 2.5px solid #0a1120;
  box-shadow: 0 0 0 2px rgba(91,140,255,.35);
  z-index: 1;
}
.dot.researcher { background: #60a5fa; box-shadow: 0 0 0 2px rgba(96,165,250,.3); }
.dot.analyst { background: #a78bfa; box-shadow: 0 0 0 2px rgba(167,139,250,.3); }
.dot.writer { background: #fbbf24; box-shadow: 0 0 0 2px rgba(251,191,36,.3); }
.dot.reviewer { background: #3ddc97; box-shadow: 0 0 0 2px rgba(61,220,151,.3); }
.line { position: absolute; left: 8.5px; top: 18px; bottom: 0; width: 2px; background: var(--border-strong); }
.body {
  background: linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.02));
  border: 1px solid var(--border); border-radius: 12px; padding: 11px 14px;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.body:hover { border-color: var(--border-strong); box-shadow: 0 10px 24px -16px rgba(91,140,255,.5); }
.head { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
.agent {
  font-size: 11px; color: #fff; border-radius: 11px;
  padding: 2px 11px; font-weight: 600;
}
.agent.planner { background: linear-gradient(135deg,#4f86f7,#7b6cf5); }
.agent.researcher { background: linear-gradient(135deg,#38bdf8,#2e86de); }
.agent.analyst { background: linear-gradient(135deg,#a78bfa,#7c64d6); }
.agent.writer { background: linear-gradient(135deg,#fbbf24,#e08a3c); }
.agent.reviewer { background: linear-gradient(135deg,#3ddc97,#22b573); }
.title { font-size: 13px; font-weight: bold; color: var(--text); }
.time { margin-left: auto; font-size: 11px; color: var(--text-dim); }
.detail { font-size: 12.5px; color: var(--text-muted); margin-top: 7px; line-height: 1.7; }
</style>
