<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-logo">🤖</span>
        <span class="brand-text">
          <span class="brand-name">多Agent协作平台</span>
          <span class="brand-sub">Multi-Agent · MCP · 异步工作流</span>
        </span>
      </div>
      <nav class="nav">
        <router-link
          v-for="item in nav"
          :key="item.key"
          class="nav-item"
          :to="item.to"
          active-class="active"
          exact-active-class="active"
        >
          <span class="nav-icon">{{ item.icon }}</span>{{ item.label }}
        </router-link>
      </nav>
      <div class="sidebar-foot">
        <button class="setting-btn" @click="showKeyModal = true">
          <span class="nav-icon">🔑</span>
          <span>API Key 设置</span>
        </button>
        <div class="foot-tip">深度调研 · 报告生成</div>
      </div>
    </aside>

    <main class="main">
      <router-view />
    </main>

    <div v-if="showKeyModal" class="modal-mask" @click.self="showKeyModal = false">
      <div class="modal">
        <div class="modal-title">API Key 设置</div>
        <p class="modal-desc">
          服务端启用鉴权后，访问接口需携带与服务器一致的 API Key。仅保存在本浏览器。
        </p>
        <input
          v-model="apiKeyInput"
          class="modal-input"
          type="password"
          placeholder="请输入 API Key"
          @keyup.enter="saveKey"
        />
        <div class="modal-actions">
          <button class="btn ghost" @click="clearKey">清除</button>
          <button class="btn ghost" @click="showKeyModal = false">取消</button>
          <button class="btn primary" @click="saveKey">保存</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { getApiKey } from './api'

const nav = [
  { key: 'workflow', label: '新建任务', icon: '🚀', to: '/' },
  { key: 'tasks', label: '任务历史', icon: '📋', to: '/tasks' },
  { key: 'agents', label: 'Agent 团队', icon: '👥', to: '/agents' },
  { key: 'tools', label: '工具库', icon: '🧰', to: '/tools' },
]

const showKeyModal = ref(false)
const apiKeyInput = ref(getApiKey())

const saveKey = () => {
  localStorage.setItem('map_api_key', apiKeyInput.value.trim())
  showKeyModal.value = false
}
const clearKey = () => {
  localStorage.removeItem('map_api_key')
  apiKeyInput.value = ''
}
</script>

<style scoped>
.layout { min-height: 100vh; }
.sidebar {
  position: fixed;
  left: 0; top: 0; bottom: 0;
  width: 238px;
  background: linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.02));
  border-right: 1px solid var(--border);
  color: var(--text);
  padding: 26px 16px 18px;
  box-sizing: border-box;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  z-index: 100;
}
.sidebar::before {
  content: "";
  position: absolute; inset: 0;
  background: radial-gradient(circle at 20% 0%, rgba(91,140,255,.16), transparent 55%);
  pointer-events: none;
}
.brand { display: flex; align-items: center; gap: 12px; padding: 0 8px; margin-bottom: 32px; position: relative; z-index: 1; }
.brand-logo {
  width: 42px; height: 42px; flex: 0 0 42px;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: 22px; border-radius: 13px;
  background: linear-gradient(135deg, #4f86f7, #7b6cf5);
  box-shadow: 0 8px 20px -6px rgba(91, 140, 255, 0.6), inset 0 1px 0 rgba(255,255,255,.25);
}
.brand-text { display: flex; flex-direction: column; }
.brand-name { font-size: 15.5px; font-weight: bold; line-height: 1.3; color: var(--text); }
.brand-sub { font-size: 9.5px; color: var(--text-dim); margin-top: 3px; letter-spacing: .4px; }
.nav { display: flex; flex-direction: column; gap: 5px; position: relative; z-index: 1; }
.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 13.5px;
  padding: 11px 13px;
  border-radius: 11px;
  cursor: pointer;
  text-align: left;
  text-decoration: none;
  transition: background 0.15s, color 0.15s;
  position: relative;
}
.nav-item:hover { background: rgba(255, 255, 255, 0.05); color: var(--text); }
.nav-item.active {
  background: linear-gradient(135deg, rgba(79,134,247,.22), rgba(123,108,245,.16));
  color: #fff; font-weight: bold;
  box-shadow: inset 0 0 0 1px rgba(120,150,255,.3);
}
.nav-item.active::before {
  content: ""; position: absolute; left: 0; top: 50%; transform: translateY(-50%);
  width: 3px; height: 19px; border-radius: 3px;
  background: linear-gradient(180deg, var(--accent), var(--accent-2));
  box-shadow: 0 0 10px var(--accent-line);
}
.nav-icon { font-size: 16px; }
.sidebar-foot { margin-top: auto; padding: 14px 8px 0; position: relative; z-index: 1; }
.setting-btn {
  width: 100%; display: flex; align-items: center; gap: 10px;
  background: none; border: 1px solid transparent; color: var(--text-muted);
  font-size: 12.5px; padding: 9px 11px; border-radius: 10px; cursor: pointer;
  margin-bottom: 10px; transition: background .15s, color .15s;
}
.setting-btn:hover { background: rgba(255,255,255,.05); color: var(--text); }
.foot-tip { font-size: 10.5px; color: var(--text-dim); padding-left: 4px; }

.modal-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: rgba(4,8,18,.62); backdrop-filter: blur(4px);
  display: flex; align-items: center; justify-content: center;
}
.modal {
  width: 420px; max-width: calc(100vw - 40px);
  background: linear-gradient(180deg, rgba(22,32,54,.96), rgba(15,23,42,.96));
  border: 1px solid rgba(120,150,255,.25); border-radius: 16px;
  padding: 24px; box-shadow: 0 24px 60px -16px rgba(0,0,0,.7);
  box-sizing: border-box;
}
.modal-title { font-size: 16px; font-weight: bold; color: #fff; margin-bottom: 10px; }
.modal-desc { font-size: 12px; color: var(--text-muted); line-height: 1.6; margin: 0 0 16px; }
.modal-input {
  width: 100%; box-sizing: border-box; padding: 11px 13px;
  background: rgba(0,0,0,.25); border: 1px solid var(--border);
  border-radius: 10px; color: #fff; font-size: 13px; outline: none;
}
.modal-input:focus { border-color: var(--accent); }
.modal-actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 18px; }
.btn { padding: 9px 16px; border-radius: 9px; font-size: 12.5px; cursor: pointer; border: 1px solid var(--border); }
.btn.ghost { background: transparent; color: var(--text-muted); }
.btn.ghost:hover { color: #fff; background: rgba(255,255,255,.06); }
.btn.primary {
  background: linear-gradient(135deg, #4f86f7, #7b6cf5); color: #fff;
  border: none; font-weight: bold;
}
.main {
  margin-left: 238px;
  min-height: 100vh;
  padding: 28px 32px; box-sizing: border-box;
  background-color: #0a1120;
  background-image:
    radial-gradient(900px 520px at 6% -10%, rgba(76, 110, 245, 0.17), transparent 60%),
    radial-gradient(820px 520px at 100% -4%, rgba(56, 160, 255, 0.12), transparent 55%),
    radial-gradient(700px 700px at 50% 115%, rgba(120, 90, 245, 0.1), transparent 60%);
}
@media (max-width: 720px) {
  .sidebar { width: 68px; }
  .brand-text, .sidebar-foot, .nav-item span:last-child { display: none; }
  .brand { justify-content: center; padding: 0; }
  .nav-item { justify-content: center; }
  .main { margin-left: 68px; }
}
</style>
