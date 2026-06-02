# Multi-Agent Systems

全栈多智能体编排平台 —— 通过可视化界面创建、配置和运行多智能体协作工作流，支持 6 种编排模式、47 个可安装技能和 MCP 工具协议。

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.10+-blue)
![Vue](https://img.shields.io/badge/vue-3.5-green)
![FastAPI](https://img.shields.io/badge/fastapi-0.111+-teal)

---

## 目录

- [功能特性](#功能特性)
- [项目结构](#项目结构)
- [快速开始](#快速开始)
- [启动服务](#启动服务)
- [工作流模式](#工作流模式)
- [可视化构建器](#可视化构建器)
- [技能系统](#技能系统)
- [MCP 工具协议](#mcp-工具协议)
- [多模型配置](#多模型配置)
- [Copilot 子系统](#copilot-子系统)
- [API 接口](#api-接口)
- [前端页面](#前端页面)
- [测试](#测试)
- [技术栈](#技术栈)
- [环境变量](#环境变量)
- [注意事项](#注意事项)

---

## 功能特性

- **6 种工作流模式** — 从单智能体对话到多智能体交接，覆盖常见的 AI 协作场景
- **可视化工作流构建器** — 拖拽式 DAG 编辑器，自由定义 Start / Agent / Logic / Finalizer / End 节点
- **技能市场集成** — 连接 SkillHub，可安装 47 个 Claude Code 技能到智能体
- **MCP 协议支持** — 通过 Model Context Protocol 连接外部工具服务器（stdio JSON-RPC）
- **多模型配置** — 支持多个 LLM 模型配置文件，可在智能体级别切换
- **实时流式执行** — SSE 流式输出，3 面板 Playground（图 + 聊天 + 追踪）
- **双语界面** — 中文 / English 一键切换
- **明暗主题** — CSS 变量驱动，localStorage 持久化
- **本地存储** — SQLite 数据库，所有数据本地化管理
- **Copilot 子系统** — 面向生物信息学数据（GEP 基因表达编程）的专用分析助手
- **207 个后端测试** — 覆盖仓库 CRUD、工具链、沙箱、LLM 操作、API 集成

---

## 项目结构

```
Multi-Agent-Systems/
├── .env.example                 # 环境变量模板
├── .gitignore
│
├── backend/                     # Python FastAPI 后端
│   ├── app/
│   │   ├── main.py              # FastAPI 入口，CORS 与生命周期
│   │   ├── routes.py            # 26 个 API 端点（Restful + SSE）
│   │   ├── schemas.py           # Pydantic v2 数据模型
│   │   ├── store.py             # 数据门面层（委托 domain/ 各仓库）
│   │   ├── runtime.py           # LLM 运行时引擎（工具调度、Agent 执行）
│   │   ├── dependencies.py      # FastAPI Depends() 依赖注入单例
│   │   ├── settings_bridge.py   # .env ↔ SQLite 配置双向桥接
│   │   ├── skillhub_client.py   # SkillHub 技能市场 API 客户端
│   │   ├── mcp_client.py        # MCP stdio JSON-RPC 客户端
│   │   ├── domain/              # 数据层 — 按实体拆分的仓库
│   │   │   ├── base.py          # SQLite 连接管理与表迁移
│   │   │   ├── agent_repo.py
│   │   │   ├── workflow_repo.py
│   │   │   ├── skill_repo.py
│   │   │   ├── mcp_repo.py
│   │   │   ├── conversation_repo.py
│   │   │   └── settings_repo.py
│   │   ├── core/                # 运行时引擎核心
│   │   │   ├── gateway.py       # OpenAI 兼容客户端工厂
│   │   │   ├── llm_ops.py       # LLM 操作（路由/规划/审查/执行/fallback）
│   │   │   ├── tool_builtin.py  # 内置文件系统工具
│   │   │   ├── tool_skill.py    # 技能执行引擎（subprocess + 依赖管理）
│   │   │   ├── tool_mcp.py      # MCP 工具桥接
│   │   │   ├── tool_retry.py    # 工具重试逻辑
│   │   │   ├── tool_registry.py # 工具调度中心
│   │   │   ├── prompts.py       # Prompt 模板
│   │   │   └── fs_sandbox.py    # 文件系统沙箱
│   │   ├── workflows/           # LangGraph 工作流
│   │   │   ├── registry.py      # WorkflowRegistry 注册中心
│   │   │   ├── base.py          # 共享工具（push/event/prompt）
│   │   │   ├── langgraph_adapter.py  # StateGraph → WorkflowGraph 转换
│   │   │   ├── custom.py        # 可视化构建器工作流
│   │   │   ├── single_agent_chat/workflow.py
│   │   │   ├── router_specialists/workflow.py
│   │   │   ├── planner_executor/workflow.py
│   │   │   ├── supervisor_dynamic/workflow.py
│   │   │   └── peer_handoff/workflow.py
│   │   └── copilot/             # Omics Copilot 子系统
│   │       ├── planner.py       # 任务规划器
│   │       ├── registry.py      # 工具注册表
│   │       └── runtime.py       # SSE 运行时
│   ├── tests/                   # 207 个 pytest 测试（15 文件）
│   ├── skills/                  # 已安装的技能文件
│   ├── settings.json            # 模型配置文件（Kimi / zhipu 等）
│   ├── requirements.txt
│   └── requirements-desktop.txt
│
├── frontend/                    # Vue 3 前端
│   ├── vite.config.js           # Vite 配置（端口 5173，代理→8011）
│   ├── index.html
│   ├── package.json
│   └── src/
│       ├── main.js              # App 启动（createApp + Pinia + Router）
│       ├── App.vue              # 根组件（i18n provide + 侧边栏 + RouterView）
│       ├── api.js               # API 客户端 + SSE 流处理
│       ├── i18n.js              # zh-CN / en-US 双语字典
│       ├── style.css            # 全局 CSS + 主题变量
│       ├── router/index.js      # 7 条路由（hash 模式）
│       ├── stores/              # Pinia 状态管理（7 个 store）
│       │   ├── agents.js
│       │   ├── workflows.js
│       │   ├── skills.js
│       │   ├── mcpServers.js
│       │   ├── settings.js
│       │   ├── chat.js
│       │   └── ui.js
│       ├── pages/               # 页面组件
│       │   ├── OverviewPage.vue
│       │   ├── SkillsPage.vue
│       │   ├── McpServicesPage.vue
│       │   ├── AgentsPage.vue
│       │   ├── WorkflowsPage.vue
│       │   ├── PlaygroundPage.vue
│       │   └── SettingsPage.vue
│       ├── components/          # 共享组件
│       │   ├── AppSidebar.vue
│       │   ├── AgentManager.vue
│       │   ├── ChatRunner.vue
│       │   ├── GraphViewer.vue
│       │   ├── TraceViewer.vue
│       │   ├── CopilotFloating.vue
│       │   ├── TemplateCards.vue
│       │   ├── WorkflowCardGrid.vue
│       │   └── builder/         # 可视化工作流构建器
│       │       ├── BuilderCanvas.vue
│       │       ├── BuilderToolbar.vue
│       │       ├── NodePalette.vue
│       │       ├── PropertyPanel.vue
│       │       └── nodes/
│       │           ├── StartNode.vue
│       │           ├── EndNode.vue
│       │           ├── AgentNode.vue
│       │           ├── LogicNode.vue
│       │           └── FinalizerNode.vue
│       └── utils/
│           ├── graph-serializer.js
│           └── template-graphs.js
│
├── docs/                        # 设计文档
│   ├── superpowers/specs/       # 架构 & 功能规格说明书
│   └── ui/                      # UI 设计系统
│
├── assets/gep/                  # GEP 基因表达编程实验数据
└── memory/                      # 智能体记忆/进化数据
```

---

## 快速开始

### 前提条件

- **Python 3.10+** — 后端运行环境
- **Node.js 18+** — 前端构建工具
- **npm 9+** — 包管理
- **OpenAI 兼容 API Key** — 至少一个 LLM 服务的 API 密钥

### 1. 克隆项目

```bash
git clone git@github.com:NierEHV/Multi-Agent-Systems.git
cd Multi-Agent-Systems
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入你的 API 密钥：

```env
OPENAI_API_KEY=sk-your-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini

# 可选：SkillHub 技能市场
SKILLHUB_API_KEY=
SKILLHUB_BASE_URL=https://www.skillhub.club/api/v1
SKILLHUB_TIMEOUT_SECONDS=20

# 可选：技能运行时 API 密钥
TAVILY_API_KEY=
OPENROUTER_API_KEY=
```

支持任何 OpenAI 兼容的 API 服务（如 Kimi、zhipu、DeepSeek 等），只需修改 `OPENAI_BASE_URL` 和 `OPENAI_MODEL`。

### 3. 安装后端依赖

```bash
cd backend

# 创建虚拟环境
python3 -m venv .venv

# 激活虚拟环境
# Linux / macOS:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 4. 安装前端依赖

```bash
cd frontend
npm install
```

---

## 启动服务

### 后端（端口 8011）

```bash
cd backend
source .venv/bin/activate   # Windows: .venv\Scripts\activate
uvicorn app.main:app --host 127.0.0.1 --port 8011 --reload
```

API 文档自动生成，启动后访问：
- Swagger UI: [http://127.0.0.1:8011/docs](http://127.0.0.1:8011/docs)
- ReDoc: [http://127.0.0.1:8011/redoc](http://127.0.0.1:8011/redoc)

### 前端（端口 5173，自动代理到后端）

```bash
cd frontend
npm run dev
```

打开浏览器访问 [http://localhost:5173](http://localhost:5173)。

### 初始设置

首次启动后端时会自动：
1. 创建 SQLite 数据库（`backend/data/playground.db`）
2. 种子化默认智能体、MCP 服务器模板和工作流模板
3. 从 `.env` 加载模型配置

后续可在前端的 **Settings** 页面管理模型配置文件（支持多个 profile 切换）。

---

## 工作流模式

平台内置 6 种经过实战验证的多智能体编排模式，全部基于 **LangGraph** 的 `StateGraph` 构建：

### 1. Single Agent Chat（单智能体对话）

最简单的模式：一个智能体直接与用户对话，可选 Finalizer 节点合成最终输出。

| 节点 | 功能 |
|------|------|
| Agent | 单智能体工具调用循环 |
| Finalizer（可选） | 对输出进行润色和总结 |

**适用场景：** 快速问答、单一任务执行、无需要协作的简单任务。

---

### 2. Router + Specialists（路由器 + 专家）

用户输入由 Router 节点分析，自动路由到最合适的专家智能体。支持 LLM 驱动的智能路由和关键词 Rule-based 兜底。

```
User → Router → Specialist A / Specialist B / Specialist C → Finalizer
```

| 节点 | 功能 |
|------|------|
| Router | 分析用户意图，选择最匹配的专家 |
| Specialist N | 各自擅长特定领域的智能体 |
| Finalizer（可选） | 合成最终回复 |

**适用场景：** 多领域客服系统、分类任务、意图识别后分派。

---

### 3. Planner + Executor（规划器 + 执行器）

复杂任务先分解为子任务，验证后并行派发给多个 Worker 执行，最后汇总。

```
User → Planner → Validator → Dispatcher → Worker A / Worker B / Worker C → Synthesizer
```

| 节点 | 功能 |
|------|------|
| Planner | 将用户需求拆解为结构化任务列表 |
| Validator | 验证任务可执行性、补充上下文 |
| Dispatcher | 为每个任务分配最合适的执行者 |
| Worker N | 执行各自分配的子任务 |
| Synthesizer | 汇总结果，生成综合输出 |

**适用场景：** 复杂研究任务、多步骤代码生成、需要并行的信息收集。

---

### 4. Supervisor Dynamic（动态监督者）

监督者审查 Worker 的输出并决定是否继续委派，支持多轮迭代直到满意。

```
User → Supervisor → Delegation → Worker A / Worker B → Review → (Delegation ↺) → Finalizer
```

| 节点 | 功能 |
|------|------|
| Supervisor | 审查任务完成度，决定下一步 |
| Delegation | 将子任务分配给指定 Worker |
| Worker N | 执行委派的任务 |
| Finalizer（可选） | 合成最终输出 |

**适用场景：** 需要质量把控的复杂任务、代码审查、迭代式内容生成。

---

### 5. Peer Handoff（点对点交接）

智能体之间自主交接任务，支持修复层和跳数追踪，模拟人类团队协作。

```
User → Router → Peer A ↔ Peer B ↔ Peer C → Finalizer
```

| 特性 | 说明 |
|------|------|
| 跳数限制 | `max_hops` 防止无限循环 |
| 修复层 | 输出不合格时自动请求修正 |
| 上下文传递 | 交接时携带完整对话历史 |
| 关键词路由 | LLM 路由失败时 fallback 到关键词匹配 |

**适用场景：** 需要多角色接力完成的对话、客户成功场景、复杂故障排除。

---

### 6. Custom（自定义 DAG）

通过可视化构建器自由拖拽创建的有向无环图（DAG）。支持以下节点类型：

| 节点类型 | 功能 |
|----------|------|
| **Start** | 入口节点 |
| **Agent** | 绑定具体智能体，支持工具调用 |
| **Logic** | 条件路由，根据 LLM 判断跳转到下一节点 |
| **Finalizer** | 最终合成，汇总多路输入 |
| **End** | 出口节点 |

每个工作流执行时都会实时生成 **Trace Event** 流，包含 `run_started`、`node_entered`、`node_exited`、`route_selected`、`message_generated` 等事件，可在 Playground 的 Trace Viewer 中实时查看。

---

## 可视化构建器

Custom 工作流类型使用拖拽式 DAG 编辑器，基于 `@vue-flow/core` 构建：

- **画布** — 无限画布，支持缩放、平移、网格对齐
- **节点面板** — 拖拽节点到画布即创建
- **属性面板** — 选中节点后编辑配置（选择智能体、设置路由条件等）
- **边连接** — 拖拽节点手柄连线
- **撤销/重做** — Ctrl+Z / Ctrl+Shift+Z
- **保存/加载** — 图形数据自动序列化为 JSON 存储

---

## 技能系统

平台通过 **SkillHub** 技能市场集成可复用的 Agent 技能。

### 技能结构

每个技能遵循标准目录结构：

```
skill-name/
├── SKILL.md          # 技能说明和触发条件
├── skill.json        # 技能元数据（名称、参数、运行时依赖）
└── [scripts/]        # 技能执行脚本（.py / .sh / .js 等）
```

### 技能管理

| 操作 | 说明 |
|------|------|
| **同步** | 从 SkillHub 拉取最新技能列表 |
| **安装** | 一键安装技能到本地 |
| **绑定** | 将技能分配给指定智能体 |
| **自定义** | 前端创建自定义技能 |

安装后，技能工具会在工作流执行时由 `tool_registry` 调度，在沙箱化的 subprocess 中运行。

---

## MCP 工具协议

支持 **Model Context Protocol** (MCP)，通过 stdio JSON-RPC 2.0 协议连接外部工具服务器。

### 内置模板

系统预置了 MCP 服务器模板：

| 模板 | 功能 |
|------|------|
| Filesystem | 文件系统读写操作 |
| Fetch | HTTP 请求工具 |
| Brave Search | 网络搜索 |

### 自定义 MCP 服务器

可在 MCP Services 页面配置任意 MCP 兼容服务器，只需提供：

- **Command** — 启动命令（如 `npx`、`python`）
- **Args** — 命令参数
- **Env Vars** — 环境变量

---

## 多模型配置

系统支持配置多个 LLM 模型配置文件（Model Profile），每个 profile 包含：

- **模型名称** — 如 `gpt-4o`、`moonshot-v1-8k`、`glm-4`
- **API Key** — 对应服务的密钥
- **Base URL** — API 端点地址
- **自定义模型 ID** — 特定模型标识符

可在 **智能体级别** 指定使用哪个 profile，实现不同智能体使用不同模型（如 Router 用小模型降低成本，Worker 用大模型保障质量）。

内置 profile 示例（`backend/settings.json`）：

```json
{
  "model_profiles": [
    {
      "id": "default",
      "name": "Kimi (moonshot-v1-8k)",
      "model_id": "moonshot-v1-8k",
      "base_url": "https://api.moonshot.cn/v1",
      "api_key": ""
    },
    {
      "id": "profile_zhipu",
      "name": "Zhipu (glm-4)",
      "model_id": "glm-4",
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "api_key": ""
    }
  ],
  "active_model_profile_id": "default"
}
```

---

## Copilot 子系统

内置 **Omics Copilot**，面向生物信息学/组学数据分析场景：

- **OmicsPlanner** — 自然语言 → 结构化任务计划
- **CopilotToolRegistry** — 注册 GEP 基因表达编程专用工具
- **CopilotRuntime** — SSE 流式执行（最多 20 步）
- **数据接入** — 直接读取 `assets/gep/` 下的实验数据

API 端点：`/api/copilot/run`（SSE StreamingResponse）

---

## API 接口

所有 API 前缀 `/api`：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/settings` | GET/PUT | 全局设置（模型配置、环境变量） |
| `/skills` | GET/POST | 技能列表、创建自定义技能 |
| `/skills/{id}` | GET/PUT/DELETE | 技能详情、更新、删除 |
| `/skills/{id}/install` | POST | 从 SkillHub 安装技能 |
| `/skills/sync` | POST | 从 SkillHub 同步最新技能 |
| `/agents` | GET/POST | 智能体列表、创建 |
| `/agents/{id}` | GET/PUT/DELETE | 智能体详情、更新、删除 |
| `/agents/{id}/bind-skills` | PUT | 绑定技能到智能体 |
| `/agents/{id}/bind-mcp` | PUT | 绑定 MCP 服务器到智能体 |
| `/workflow-templates` | GET | 工作流模板列表（含所需智能体数） |
| `/workflows` | GET/POST | 工作流列表、创建 |
| `/workflows/{id}` | GET/PUT/DELETE | 工作流详情、更新、删除 |
| `/workflows/{id}/graph` | GET | 工作流可视化图数据 |
| `/workflows/run` | POST | **执行工作流**（SSE 流式响应） |
| `/mcp-servers` | GET/POST | MCP 服务器列表、创建 |
| `/mcp-servers/{id}` | GET/PUT/DELETE | MCP 服务器详情、更新、删除 |
| `/conversations` | GET/POST | 对话列表、创建 |
| `/conversations/{id}` | GET/DELETE | 对话详情（含消息）、删除 |
| `/copilot/run` | POST | Copilot 执行（SSE 流式响应） |

### SSE 流式响应

`POST /api/workflows/run` 和 `POST /api/copilot/run` 返回 `text/event-stream` 格式的流式响应：

```
event: run_started
data: {"conversation_id": "...", "workflow_id": "...", ...}

event: node_entered
data: {"node_id": "router", "node_label": "Router", ...}

event: message_generated
data: {"node_id": "agent_1", "content": "...", ...}

event: run_finished
data: {"conversation_id": "...", "node_labels": {...}, ...}
```

前端 `api.js` 中 `runWorkflowStream()` 函数通过 `ReadableStream` 消费这些事件，实时更新 UI。

---

## 前端页面

| 路由 | 页面 | 功能 |
|------|------|------|
| `/` | Overview | 总览页，项目简介与快速入口 |
| `/skills` | Skills | 技能管理（创建/删除/市场同步） |
| `/mcp-services` | MCP | MCP 服务器管理 |
| `/agents` | Agents | 智能体 CRUD（绑定技能/MCP/模型） |
| `/workflows` | Workflows | 工作流管理（模板选择 + 可视化构建器） |
| `/playground` | Playground | 3 面板执行界面（图 + 聊天 + 追踪） |
| `/settings` | Settings | 模型配置、环境变量管理 |

### Playground 3 面板布局

```
┌──────────────────────────────────────────────┐
│  [Graph Panel]      │  [Chat Panel]          │
│                     │                        │
│  工作流可视化图      │  Markdown 对话界面       │
│  实时高亮当前节点     │  输入框发送消息          │
│                     │  SSE 流式输出           │
│                     │                        │
├─────────────────────┤                        │
│  [Trace Panel]      │                        │
│                     │                        │
│  执行追踪事件列表     │                        │
│  节点出入 / 路由决策   │                        │
│  消息生成 / 状态更新   │                        │
└──────────────────────────────────────────────┘
```

---

## 测试

```bash
cd backend
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pytest tests/ -v
```

当前共 **207 个测试**，覆盖：

| 测试文件 | 覆盖范围 |
|----------|----------|
| `test_agent_repo.py` | 智能体 CRUD、技能/MCP 绑定 |
| `test_workflow_repo.py` | 工作流 CRUD、模板 |
| `test_skill_repo.py` | 技能 CRUD、文件安装、市场同步 |
| `test_mcp_repo.py` | MCP 服务器 CRUD |
| `test_conversation_repo.py` | 对话与消息存储 |
| `test_settings_repo.py` | 设置读写 |
| `test_tool_builtin.py` | 文件系统工具（读/写/列表/搜索） |
| `test_tool_skill.py` | 技能工具执行与依赖准备 |
| `test_tool_mcp.py` | MCP 工具桥接 |
| `test_tool_registry.py` | 工具调度与分发 |
| `test_fs_sandbox.py` | 文件系统沙箱路径校验 |
| `test_llm_ops.py` | LLM 路由、规划、审查、fallback |
| `test_routes.py` | FastAPI 集成测试（TestClient） |

---

## 技术栈

### 后端

| 技术 | 用途 |
|------|------|
| **FastAPI 0.111+** | Web 框架 |
| **Uvicorn** | ASGI 服务器 |
| **Pydantic v2** | 数据校验与序列化 |
| **OpenAI SDK 1.40+** | LLM API 调用（兼容多服务商） |
| **LangGraph 0.2+** | 多智能体工作流编排 |
| **SQLite3** | 本地持久化（raw sqlite3，无 ORM） |
| **python-dotenv** | 环境变量管理 |

### 前端

| 技术 | 用途 |
|------|------|
| **Vue 3.5** (Composition API) | UI 框架 |
| **Vite 6** | 构建工具 |
| **Pinia 2.3** | 状态管理 |
| **Vue Router 4.6** | 路由（hash 模式） |
| **@vue-flow/core 1.48** | 可视化 DAG 编辑器 |
| **dagre** | 图形布局算法 |
| **marked 15** | Markdown 渲染 |
| **lucide-vue-next** | 图标库 |

---

## 环境变量

| 变量 | 必填 | 说明 |
|------|------|------|
| `OPENAI_API_KEY` | **是** | LLM API 密钥 |
| `OPENAI_BASE_URL` | 否 | API 端点（默认 `https://api.openai.com/v1`） |
| `OPENAI_MODEL` | 否 | 默认模型（默认 `gpt-4o-mini`） |
| `SKILLHUB_API_KEY` | 否 | SkillHub 技能市场密钥 |
| `SKILLHUB_BASE_URL` | 否 | SkillHub API 地址 |
| `SKILLHUB_TIMEOUT_SECONDS` | 否 | SkillHub 请求超时（默认 20） |
| `TAVILY_API_KEY` | 否 | 给技能使用的 Tavily 搜索密钥 |
| `OPENROUTER_API_KEY` | 否 | 给技能使用的 OpenRouter 密钥 |

---

## 注意事项

1. **API 密钥安全** — 不要将 `.env` 文件提交到版本控制（已加入 `.gitignore`）
2. **技能目录** — 技能文件存放在 `backend/skills/`，数据库记录与文件系统保持同步
3. **SQLite 数据库** — 位于 `backend/data/playground.db`，删除即重置所有数据
4. **运行时环境** — 技能执行会在 `backend/.runtime/` 下创建临时 venv/node_modules
5. **端口配置** — 后端默认 8011，前端 5173，确保端口可用
6. **CORS** — 后端仅允许 `localhost:5173`，生产部署需调整
7. **MCP 服务器** — 需要本地安装对应运行时（如 Node.js 用于 `npx` 命令）
8. **开发模式** — 前端 dev server 自动代理 `/api` 到后端，无需额外配置

---

## License

MIT
