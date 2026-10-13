# 系统架构说明

## 1. 总体定位

多 Agent 协作与工作流编排平台：把一个复杂目标（如「深度调研 → 报告生成」）自动拆解为可执行子任务，由多个专职 Agent 协作完成，支持外部工具（MCP）、异步执行、长期记忆与质量评测。

## 2. 分层架构

```
┌──────────────────────────────────────────────┐
│  前端 Vue3（Vite）                            │
│  新建任务 · 实时流水线(SSE) · 历史 · 团队/工具 │
└───────────────┬──────────────────────────────┘
                │ HTTP / SSE
┌───────────────▼──────────────────────────────┐
│  API 服务（FastAPI / Uvicorn）                │
│  路由 · 任务投递 · SSE 桥接 · 工具/MCP 管理    │
└───────┬───────────────────────┬──────────────┘
        │ Celery(broker)        │ Redis
        ▼                       ▼
┌─────────────────┐      ┌─────────────────────┐
│ Celery Worker   │      │ Redis               │
│ LangGraph 执行  │      │ DB0 任务态 / 事件    │
│ 多 Agent 工作流 │      │ DB1 broker / DB2 结果│
└───────┬─────────┘      └─────────────────────┘
        │ 调用工具
        ▼
┌──────────────────────────────────────────────┐
│ 工具层：内置工具 + MCP 外部工具 + 记忆         │
│ knowledge_search · save/recall_memory        │
│ MCP demo: current_time · calculate           │
│ MCP utility: http_fetch · date_calc ·         │
│   unit_convert · text_stats · gen_uuid …      │
└───────┬──────────────────────────────────────┘
        ▼
┌──────────────────────────────────────────────┐
│ RAG / 模型层                                  │
│ bge-m3 嵌入 · Chroma 稠密 · BM25 关键词       │
│ RRF 融合 · bge-reranker-v2-m3 重排            │
│ DeepSeek（flash 常规 / pro 规划）             │
└──────────────────────────────────────────────┘
```

## 3. 工作流（LangGraph）

节点顺序（开启人机协同 `ENABLE_HUMAN_IN_LOOP=true` 时含两个审批门）：

```
START → Planner →[计划审批]→ Researcher → Analyst → Writer → Reviewer →[最终审批]→ END
            ▲          驳回          ▲              │
            └───────────────────────┘ └──────────────┘
计划驳回 → Planner；审校不通过（未达上限）→ Writer；最终审批驳回 → Writer。
```

- **Planner**：用强推理模型（pro）把目标拆成结构化子任务计划（JSON），计划驳回时参考人工反馈重规划。
- **计划审批门**：`interrupt()` 暂停，人工确认计划。
- **Researcher**：工具型 Agent，多轮调用 `knowledge_search` / `recall_memory` / `save_memory` 及 MCP 工具，产出带来源的调研笔记。
- **Analyst**：归纳、对比、形成关键结论。
- **Writer**：撰写结构化报告（含审校/人工反馈时修订）。
- **Reviewer**：对报告打分（事实一致性、引用完整性、表达），≥80 通过，否则在 `review_max_revisions` 内打回 Writer。
- **最终审批门**：`interrupt()` 暂停，人工确认定稿或驳回修改。

## 4. 异步与实时进度

- API 收到目标后在 Redis 创建任务记录，通过 Celery 投递给 Worker，立即返回任务 ID（不阻塞）。
- Worker 执行图，每个节点完成时：更新 Redis 任务记录，并向 `map:task:{id}:events` 频道发布事件。
- 前端通过 `GET /api/tasks/{id}/stream`（SSE）订阅：服务端先补发快照，再转发 Redis 事件，定时发送心跳，终态后关闭。
- 人机协同：图在审批门暂停时，Worker 置任务为 `waiting_human` 并结束当前 Celery 任务；前端展示审批卡片，经 `POST /api/tasks/{id}/resume` 提交决定后，由恢复任务续跑，SSE 保持连接并推送后续进度。

## 5. 记忆与检索

- **短期记忆**：滑动窗口保留最近 N 轮消息。
- **长期记忆**：独立 Chroma collection，按语义存取结论/经验。
- **知识库混合检索**：向量（语义）+ BM25（关键词）→ RRF 倒数排名融合（免调参）→ CrossEncoder 重排，兼顾召回与精度。

## 6. 关键工程决策

- **模型分级**：规划/复杂判断用 pro，常规生成与工具调用用 flash，降低成本与延迟。
- **重依赖懒加载 + 分层运行**：在开启 Smart App Control 的 Windows 上，Web/Agent 层本地运行，RAG/模型层在 Docker（WSL2 Linux）运行；模型经本地 HuggingFace 缓存离线加载。
- **进程隔离**：API 与 Worker 分离，状态统一存 Redis；Worker 启动时自行注册内置工具。

## 7. 部署形态

- **Docker Compose**：redis / api / worker 三服务（见根目录 `docker-compose.yml`）。
- **Kubernetes**：Namespace、ConfigMap、Secret、PVC、Redis、API、Worker、Ingress（见 `k8s/`，`kubectl kustomize` 校验）。
