# Multi-Agent Platform（多 Agent 协作与工作流编排平台）

面向复杂任务的多智能体协作系统：用户用自然语言提交目标，系统自动进行**任务规划、分派给多个专职 Agent 协作完成**，支持 MCP 工具生态、短期/长期记忆、**人机协同审批（Human-in-the-Loop）**、异步任务执行、SSE 工作流可视化与质量评测。

默认业务场景：**深度调研 → 报告生成**（规划 → 多源检索 → 分析 → 撰写 → 审校）。

## 功能截图

| 新建任务 | 任务历史 |
| --- | --- |
| ![新建任务](docs/screenshots/01-new-task.png) | ![任务历史](docs/screenshots/02-task-history.png) |

**任务详情**：工作流流水线 + 执行轨迹（图中为 Reviewer 打回 Writer 返工 1 次后的完整流程）

![任务详情](docs/screenshots/03-task-detail.png)

**人机协同 · 计划审批门（Human-in-the-Loop）**：Planner 拆解的子任务计划，人工批准或填写修改意见驳回后才继续执行

![计划审批门](docs/screenshots/04-plan-approval.png)

**完整执行轨迹**：规划 → 调研 → 分析 → 撰写 → 审校 → 最终审批

![执行轨迹](docs/screenshots/05-execution-trace.png)

**最终报告**：审校评分 88、返工 1 次、约 7200 字

![最终报告](docs/screenshots/06-final-report.png)

| Agent 团队 | 工具库（3 个内置 + 8 个 MCP 工具） |
| --- | --- |
| ![Agent 团队](docs/screenshots/07-agents.png) | ![工具库](docs/screenshots/08-tools.png) |

**评测报告**：5 个基准用例，成功率 100%、裁判综合分 88

![评测报告](docs/screenshots/09-evaluation-report.png)

## 技术栈

| 层 | 技术 |
| --- | --- |
| 后端 | Python 3.13 · FastAPI · Uvicorn |
| Agent 编排 | LangGraph（多 Agent 图 + 条件边返工）· LangChain-Core |
| 大模型 | DeepSeek：`deepseek-flash`（常规生成/工具调用）＋ `deepseek-v4-pro`（Planner 复杂规划） |
| 工具协议 | MCP（Model Context Protocol，stdio / SSE / HTTP） |
| 记忆 / RAG | ChromaDB · bge-m3 嵌入 · BM25 关键词 · RRF 融合 · bge-reranker-v2-m3 重排 |
| 异步任务 | Redis · Celery · SSE 实时进度 |
| 前端 | Vue3 · Vite · Axios |
| 部署 | Docker Compose（redis/api/worker）· Kubernetes（Kustomize） |

## 工作流

开启人机协同（`ENABLE_HUMAN_IN_LOOP=true`）时，含计划审批门与最终审批门：

```
START → Planner →[计划审批]→ Researcher → Analyst → Writer → Reviewer →[最终审批]→ END
            ▲        驳回             ▲              │
            └──────────────────────┘ └──────────────┘
   计划驳回 → 带反馈回到 Planner；审校不通过（未达上限）→ 回到 Writer；
   最终审批驳回 → 带人工意见回到 Writer。
```

关闭人机协同时，两个审批门自动跳过，流程为：

```
START → Planner → Researcher → Analyst → Writer → Reviewer → END
                       ▲              │
                       └──────────────┘   Reviewer 不通过且未达上限 → 回到 Writer
```

- **Planner**：把目标拆成结构化子任务计划（JSON），计划驳回时参考人工反馈重规划。
- **计划审批门**：暂停等待人工确认计划。
- **Researcher**：工具型 Agent，多轮调用知识库检索 / 长期记忆 / MCP 工具，产出带来源的调研笔记。
- **Analyst**：归纳、对比、形成关键结论。
- **Writer**：撰写结构化报告（含审校/人工反馈时修订）。
- **Reviewer**：对报告打分，≥80 通过，否则在次数上限内打回 Writer。
- **最终审批门**：报告通过审校后，人工确认定稿或驳回修改。

## 人机协同（Human-in-the-Loop）

基于 LangGraph 的 `interrupt()` / `Command(resume=...)` 实现：

- 工作流在审批门暂停时，任务状态置为 `waiting_human`，前端实时展示审批卡片（计划明细 / 报告预览 + 修改意见 + 批准/驳回）。
- 人工决定通过 `POST /api/tasks/{id}/resume` 提交，Celery 恢复执行；SSE 全程保持连接并推送后续进度。
- 开关由 `ENABLE_HUMAN_IN_LOOP` 控制（默认 `false`，Docker Compose 中置为 `true`）。
- **检查点持久化**：工作流状态存入 Redis（`langgraph-checkpoint-redis`，需 RediSearch，故使用 `redis/redis-stack-server` 镜像），暂停/恢复可跨 Celery 进程、重启后仍可恢复；`ENABLE_REDIS_CHECKPOINT=false` 时降级为内存检查点。
- Worker 进程启动时同样注册全部内置工具与 MCP 工具，保证实际执行 Agent 的工具集与 API 一致。

## MCP 工具

| 服务器 | 工具 |
| --- | --- |
| demo-tools | `current_time`（时间）、`calculate`（安全数学计算） |
| utility-tools | `http_fetch`（网页抓取）、`date_calc`（日期计算）、`unit_convert`（单位换算）、`text_stats`（文本统计）、`gen_uuid`（UUID）、`random_number`（随机数） |

两个服务器均为 stdio 传输，在 `backend/app/mcp/servers.json` 注册，由 MCP 连接器统一发现并包装为工具；utility-tools 仅依赖 Python 标准库。

此外提供一个 **远程 MCP 示例 `remote_mcp_server.py`**，演示 streamable-http 传输（复用 utility 工具）：

```bash
cd backend
python -m app.mcp.remote_mcp_server   # 常驻监听 0.0.0.0:9000，端点 /mcp
```

客户端以 HTTP 类型接入（`servers.json` 中 `"type": "http"`、`"url": "http://localhost:9000/mcp"`）。stdio 适合本地工具（各客户端起子进程），HTTP 适合部署为共享服务（多客户端、可鉴权、可加负载均衡）。

## 目录结构

```
multi-agent-platform/
├── backend/
│   ├── app/
│   │   ├── core/         # 配置、日志、异常、metrics、Redis
│   │   ├── api/routes/   # 任务、Agent、文档、工具、metrics、健康检查
│   │   ├── agents/       # Planner / 专职 Agent / LangGraph 图 / 工具循环
│   │   ├── mcp/          # 工具抽象、注册中心、MCP 连接器、内置与演示工具
│   │   ├── memory/       # 短期（滑窗）/ 长期（向量）记忆
│   │   ├── rag/          # 嵌入、知识库（混合检索 + 重排）
│   │   ├── workers/      # Celery 应用与工作流任务
│   │   ├── evaluation/   # 报告质量裁判
│   │   ├── schemas/      # Pydantic 模型
│   │   └── services/     # LLM、任务服务、任务存储
│   ├── tests/            # 44 个纯逻辑用例（pytest）
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/             # Vue3 + Vite（流水线 / 历史 / 团队 / 工具库）
├── k8s/                  # Kubernetes manifests（Kustomize）
├── data/                 # 持久化（上传文件、向量库）
├── docs/                 # 架构说明、评测报告
├── scripts/              # 批量评测等脚本
└── docker-compose.yml
```

## 快速开始

### Docker Compose（推荐）

```bash
# 根目录准备 .env（参考 .env.example，填入 DEEPSEEK_API_KEY）
docker compose up -d --build
# 前端（Nginx 托管）: http://localhost:8080
# api: http://localhost:8000  文档: http://localhost:8000/docs
```

前端容器内置：构建产物由 Nginx 托管，`try_files` 提供 SPA 回退（子路径刷新不 404），`/api` 反向代理到 API 并关闭缓冲以支持 SSE。

### 本地开发

后端：

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

前端：

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173 （/api 已代理到 8000）
```

### Kubernetes

```bash
kubectl kustomize k8s | kubectl apply -f -
# 部署前用真实 Key 创建 Secret：
# kubectl create secret generic map-secret -n multi-agent-platform \
#   --from-literal=DEEPSEEK_API_KEY=<KEY>
```

## 部署到服务器：开启接口鉴权（可选）

本地开发默认**不启用**接口鉴权（`API_KEY` 留空，开箱即用）。把服务部署到公网 / 服务器时，建议开启，避免接口被陌生人随意调用。

**1. 生成一个强随机密钥：**

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"   # 或：openssl rand -hex 32
```

**2. 写入根目录 `.env`**（与 `DEEPSEEK_API_KEY` 同文件，api 与 worker 都会加载）：

```dotenv
API_KEY=上一步生成的密钥
RATE_LIMIT_PER_MINUTE=60        # 可选，限流阈值
```

> 也可在 `docker-compose.yml` 的 `api` 服务 `environment` 下加 `API_KEY: "..."`；鉴权只在 api 服务生效，worker 不对外提供 HTTP。

**3. 让配置生效**（仅重建 api，不影响已在 Redis 里的任务）：

```bash
docker compose up -d api
```

**4. 前端填入同一个密钥**：打开页面，点左下角「API Key 设置」粘贴保存。密钥存在浏览器 localStorage，前端会在所有 `/api` 请求的 `X-API-Key` 头里自动携带；SSE（EventSource 无法自定义头）自动改用 `?api_key=` 携带。

**5. 验证：**

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://<服务器IP>:8000/api/tasks                                # 未带 Key -> 401
curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: <密钥>" http://<服务器IP>:8000/api/tasks         # 带 Key -> 200
```

行为说明：

- 未配置 `API_KEY` 时鉴权关闭，直接可访问（本地开发）。
- `/health`、`/docs`、`/openapi.json` 始终放行，便于健康检查与调试。
- 公网建议进一步：前端经 Nginx 用 **HTTPS** 反代、只暴露必要端口、按需收紧 `RATE_LIMIT_PER_MINUTE`。

## 主要接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| POST | `/api/tasks` | 提交目标，返回任务 ID（Celery 异步执行） |
| GET | `/api/tasks` | 任务列表 |
| GET | `/api/tasks/{id}` | 查询任务状态与结果 |
| GET | `/api/tasks/{id}/stream` | SSE 实时进度 |
| POST | `/api/tasks/{id}/resume` | 人机协同：提交批准/驳回（含修改意见） |
| GET | `/api/agents` | 专职 Agent 目录 |
| GET | `/api/tools` | 可用工具（内置 + MCP） |
| POST | `/api/tools/call` | 直接调用工具 |
| POST | `/api/documents` | 索引文档（.txt/.md/.docx） |
| GET | `/api/metrics` | 运行指标 |

## 评测结果

对 5 个基准目标（知识库问答 + 通用调研混合）运行完整工作流，并用裁判模型从目标覆盖、证据忠实、结构条理三维评分：

| 指标 | 结果 |
| --- | --- |
| 任务成功率 | **100%（5/5）** |
| 平均审校分（Reviewer） | **88** |
| 裁判综合分 | **88** |
| 目标覆盖 / 证据忠实 / 结构条理 | 88 / 89 / 94 |
| 平均耗时 | 52.8 s |
| 平均报告篇幅 | 3679 字 |

复现评测：

```bash
cd backend
.venv\Scripts\python.exe ..\scripts\run_evaluation.py
# 输出 docs/evaluation_report.json 与 docs/evaluation_report.html
```

## 测试

```bash
cd backend
pytest -q          # 44 个纯逻辑用例（切块 / RRF / 记忆 / 注册中心 / JSON 解析 / 安全求值 / 安全加固 / 审批门 / 暂停检测 / 鉴权）
```

## 安全加固

- **API Key 鉴权**：配置 `API_KEY` 后，`/api` 请求需携带 `X-API-Key` 头（SSE 走 `?api_key=`），未配置则不启用（本地开发）。完整的服务器开启步骤见「[部署到服务器：开启接口鉴权](#部署到服务器开启接口鉴权可选)」。
- **限流**：基于 Redis 的固定窗口（`RATE_LIMIT_PER_MINUTE`，默认 60），按客户端 IP 计数，跨多 worker 一致，超限返回 429；限流组件异常时自动放行，不阻断服务。
- **SSRF 防护**：`http_fetch` 解析目标主机后，用 `ipaddress` 拦截本机、私网、链路本地（含云元数据 `169.254.*`）、保留与多播地址；重定向目标同样校验，且只允许 http/https。
- **子进程环境隔离**：MCP stdio 子进程默认只继承白名单环境变量（`PATH`/`SYSTEMROOT`/`TEMP` 等），不向其泄露主机 API Key，需显式传入的变量通过 `servers.json` 的 `env` 提供。
- **异常状态码**：业务异常按类型映射正确 HTTP 状态码（如限流 429、超时 504、工具不存在 404、参数错误 422、LLM 上游故障 502、鉴权失败 401），不再一律返回 400。

## 关键工程决策

- **模型分级降本**：规划用 pro，常规生成与工具调用用 flash。
- **重依赖懒加载 + 分层运行**：在开启 Smart App Control 的 Windows 上，Web/Agent 层本地运行，RAG/模型层在 Docker（WSL2）运行，模型经本地 HuggingFace 缓存离线加载。
- **进程隔离、状态共享**：API 与 Worker 分离，任务状态统一存 Redis，进度经 Redis Pub/Sub → SSE 推送。
- **免调参混合检索**：向量 + BM25 经 RRF 融合，再用 CrossEncoder 重排。

## 文档

- [系统架构说明](docs/architecture.md)
- [评测报告（HTML）](docs/evaluation_report.html)
