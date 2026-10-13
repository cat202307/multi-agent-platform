import { createRouter, createWebHistory } from 'vue-router'
import WorkflowView from '../views/WorkflowView.vue'
import TasksView from '../views/TasksView.vue'
import AgentsView from '../views/AgentsView.vue'
import ToolsView from '../views/ToolsView.vue'

const routes = [
  { path: '/', name: 'workflow', component: WorkflowView },
  { path: '/tasks', name: 'tasks', component: TasksView },
  { path: '/agents', name: 'agents', component: AgentsView },
  { path: '/tools', name: 'tools', component: ToolsView },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
