# Multi-Agent Systems — 完整功能架构详表

> 用于迁移到其他 Agent 框架时的功能参考。涵盖每一个模块、每一个函数、每一个数据结构。

---

## 目录

1. [技术栈](#1-技术栈)
2. [目录结构](#2-目录结构)
3. [数据模型完整定义](#3-数据模型完整定义)
4. [数据库表结构](#4-数据库表结构)
5. [API 端点完整手册](#5-api-端点完整手册)
6. [运行时引擎](#6-运行时引擎)
7. [MCP 客户端协议](#7-mcp-客户端协议)
8. [Skills 系统完整链路](#8-skills-系统完整链路)
9. [5种工作流类型详解](#9-5种工作流类型详解)
10. [文件系统工具](#10-文件系统工具)
11. [前端架构](#11-前端架构)
12. [国际化与主题系统](#12-国际化与主题系统)
13. [工作流执行完整链路](#13-工作流执行完整链路)
14. [种子数据](#14-种子数据)
15. [配置系统](#15-配置系统)
16. [关键设计决策](#16-关键设计决策)

---

## 1. 技术栈

| 层次 | 技术 | 版本/说明 |
|------|------|-----------|
| 后端运行时 | Python | 3.11+ (使用 `str \| None` 语法) |
| HTTP 框架 | FastAPI | `APIRouter`, `StreamingResponse`, `HTTPException` |
| 工作流引擎 | LangGraph | `StateGraph`, `START`, `END`, `add_conditional_edges` |
| LLM 调用 | OpenAI Python client `openai.OpenAI` | 兼容任何 OpenAI-compatible API（DeepSeek、zhipu、Kimi 等） |
| 数据模型 | Pydantic v2 | `BaseModel`, `Field`, `Literal` |
| 数据库 | SQLite3 | `sqlite3.Row` row factory |
| 进程管理 | `subprocess.Popen` | MCP 客户端 + Skill 工具执行 |
| 前端框架 | Vue 3 Composition API | `<script setup>` 语法 |
| 构建工具 | Vite | `vite.config.js` |
| 状态管理 | 无 Vue Router / Pinia | 所有状态在 `App.vue`，通过 `props`/`emits` 向下传递 |
| 图标库 | lucide-vue-next | `Server`, `Plus`, `Trash2`, `Pencil`, `ChevronDown` 等 |
| 国际化 | 自定义 i18n | `provide`/`inject` 模式，`zh-CN` / `en-US` 双语言 |
| 主题 | CSS 变量 | `[data-theme="dark"]` 切换，`localStorage` 持久化 |

---

## 2. 目录结构

```
Multi-Agent Systems/
├── PROJECT_SUMMARY.md             # 本文件
├── .env                           # API keys (LLM_API_KEY, LLM_BASE_URL 等)
├── backend/
│   ├── settings.json              # 模型配置文件（Kimi, zhipu 等预设）
│   ├── desktop_entry.py           # uvicorn 启动入口（默认端口 8011）
│   ├── test_mcp_server.py         # MCP 测试服务器（JSON-RPC 2.0 over stdio）
│   ├── requirements.txt           # Python 依赖
│   ├── requirements-desktop.txt   # 桌面端额外依赖
│   ├── data/                      # SQLite 数据库文件目录
│   ├── skills/                    # 用户创建的 Skills 文件存储
│   └── app/
│       ├── __init__.py
│       ├── main.py                # FastAPI app: CORS, startup event → seed_defaults()
│       ├── schemas.py             # 全部 Pydantic v2 数据模型（~250行）
│       ├── store.py               # SQLite 持久化层（~2115行）
│       ├── routes.py              # 26 个 API 端点（~555行）
│       ├── runtime.py             # 核心 LLM 执行引擎（~3500行）
│       ├── mcp_client.py          # MCP stdio JSON-RPC 客户端（~209行）
│       ├── skillhub_client.py     # SkillHub 市场客户端（~358行）
│       ├── settings_bridge.py     # 环境变量/设置桥接（~272行）
│       └── workflows/
│           ├── langgraph_adapter.py         # StateGraph → WorkflowGraph 转换
│           ├── router_specialists/
│           │   ├── workflow.py              # Router → Specialist → Finalizer
│           │   └── prompts.py               # Router/Finalizer 提示词构建
│           ├── planner_executor/
│           │   ├── workflow.py              # Planner → Validator → Workers → Synthesizer
│           │   └── prompts.py
│           ├── supervisor_dynamic/
│           │   ├── workflow.py              # Supervisor → Workers 循环
│           │   └── prompts.py
│           ├── single_agent_chat/
│           │   ├── workflow.py              # 单 Agent 直接对话
│           │   └── prompts.py
│           └── peer_handoff/
│               ├── workflow.py              # Router → Peer Zone → Finalizer
│               └── prompts.py
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.js                # Vue app 入口（createApp + mount）
        ├── App.vue                # 根组件（~791行）— 所有全局状态
        ├── api.js                 # API 客户端 + SSE 流解析（~268行）
        ├── i18n.js                # 中/英双语字典 + 工具函数（~484行）
        ├── style.css              # 全局样式 + CSS 变量主题
        ├── components/
        │   ├── AgentManager.vue   # Agent CRUD 网格 + 编辑模态框 + 多选下拉（~869行）
        │   ├── WorkflowManager.vue# Workflow CRUD 列表（~299行）
        │   ├── ChatRunner.vue     # 聊天 UI + Markdown 渲染（~194行）
        │   ├── GraphViewer.vue    # SVG 工作流可视化 + 节点高亮（~589行）
        │   └── TraceViewer.vue    # 运行时 Trace 事件面板
        └── pages/
            ├── OverviewPage.vue   # 概览/引导页
            ├── SkillsPage.vue     # 技能管理（创建/删除）
            ├── McpServicesPage.vue# MCP 服务管理（创建/编辑/删除）
            ├── AgentsPage.vue     # Agent 管理（创建/编辑/删除 + Skills/MCP 绑定）
            ├── WorkflowsPage.vue  # 工作流管理（创建/编辑/删除）
            ├── PlaygroundPage.vue # 三栏运行界面（Graph + Chat + Trace）
            └── SettingsPage.vue   # 系统设置（模型配置组 + 环境变量）
```

---

## 3. 数据模型完整定义

### 3.1 枚举 / Literal 类型

```python
# 5种工作流类型
WorkflowType = Literal[
    "router_specialists",    # 路由 → 专家 → 合成
    "planner_executor",      # 规划 → 工人 → 合成
    "supervisor_dynamic",    # 监督 → 工人循环
    "single_agent_chat",     # 单 Agent 对话
    "peer_handoff",          # 对等交接协作
]

# Agent 内置能力
BuiltinCapability = Literal[
    "filesystem",            # 全部文件系统能力（含读写）
    "fs_list",               # 仅列表/搜索
    "fs_read",               # 仅读取
    "fs_write",              # 仅写入
]

# Trace 事件类型（7种）
TraceEventType = Literal[
    "run_started",           # 工作流启动
    "node_entered",          # 进入节点
    "node_exited",           # 离开节点
    "route_selected",        # 路由选择结果
    "message_generated",     # 消息生成
    "state_updated",         # 状态更新（工具调用等）
    "run_finished",          # 工作流完成
]
```

### 3.2 Agent 定义

```python
class AgentDefinitionCreate(BaseModel):
    name: str                       # 1-80 字符
    description: str                # 1-200 字符
    system_prompt: str              # 至少1字符（实际限制5000）
    model: str | None = None        # 模型名（全局默认时为空）
    model_profile_id: str | None = None       # 绑定的模型配置组 ID
    skill_ids: list[str] = []                 # 绑定的 Skills ID 列表
    builtin_capabilities: list[BuiltinCapability] = []
    mcp_server_ids: list[str] = []            # 绑定的 MCP 服务器 ID 列表

class AgentDefinition(AgentDefinitionCreate):
    id: str                         # 格式: agent_{8位hex}
    created_at: str                 # ISO 时间戳
```

### 3.3 Skill 定义

```python
class SkillDefinitionCreate(BaseModel):
    name: str                       # 1-80 字符
    description: str                # 1-200 字符
    instruction: str                # 至少1字符（注入到系统提示词中）

class SkillDefinition(SkillDefinitionCreate):
    id: str                         # 格式: skill_{8位hex}
    source_provider: str | None     # "skillhub" 或 None
    source_skill_id: str | None     # SkillHub 上的远端 ID
    tool: dict[str, Any] | None     # 工具配置 {command, input_schema, ...}
    local_path: str | None          # 本地文件路径
    runtime_preflight: dict | None  # 运行时预检信息（由 runtime 填充）
```

### 3.4 MCP Server 定义

```python
class MCPServerConfig(BaseModel):
    command: str                    # 可执行命令（python, npx, node 等）
    args: list[str] = []            # 命令行参数列表
    env: dict[str, str] = {}        # 环境变量键值对

class MCPServerCreate(BaseModel):
    name: str                       # 1-80 字符
    description: str = ""           # 可选描述
    config: MCPServerConfig         # 服务器配置

class MCPServerDefinition(MCPServerCreate):
    id: str                         # 格式: mcp_{8位hex}

class MCPServerUpdate(BaseModel):
    name: str
    description: str = ""
    config: MCPServerConfig
```

### 3.5 Workflow 定义

```python
class WorkflowDefinitionCreate(BaseModel):
    name: str                       # 1-80 字符
    type: WorkflowType              # 工作流类型
    specialist_agent_ids: list[str] = []  # 绑定的 Agent ID 列表
    router_prompt: str = "You are a workflow router..."  # Router 提示词
    finalizer_enabled: bool = True  # 是否启用 Finalizer 合成节点

class WorkflowDefinition(WorkflowDefinitionCreate):
    id: str                         # 格式: wf_{8位hex}
    created_at: str

class WorkflowDefinitionUpdate(BaseModel):
    # 同 WorkflowDefinitionCreate 全部字段（不含 id）
```

### 3.6 Workflow Graph 可视化

```python
class WorkflowNode(BaseModel):
    id: str                         # 节点唯一标识
    label: str                      # 显示名称
    kind: Literal["start", "logic", "agent", "final", "end", "group"]
    parent_id: str | None = None    # 父节点 ID（用于子图嵌套）

class WorkflowEdge(BaseModel):
    source: str                     # 源节点 ID
    target: str                     # 目标节点 ID
    label: str | None = None        # 边标签

class WorkflowGraph(BaseModel):
    nodes: list[WorkflowNode]
    edges: list[WorkflowEdge]
```

### 3.7 Workflow Template

```python
class WorkflowTemplate(BaseModel):
    type: WorkflowType              # 工作流类型
    label: str                      # 人类可读标签
    description: str                # 模板描述
    required_agent_count: int       # 该类型至少需要的 Agent 数量
```

### 3.8 Trace Event

```python
class TraceEvent(BaseModel):
    type: TraceEventType            # 事件类型
    title: str                      # 短标题
    detail: str                     # 详细描述
    at: str = utc_now_iso()         # UTC 时间戳
    payload: dict[str, Any] = {}    # 附加数据（agent_id, node_id, preview 等）
```

### 3.9 Run / Response

```python
class WorkflowRunRequest(BaseModel):
    workflow_id: str                # 目标工作流 ID
    user_input: str                 # 用户输入文本
    conversation_id: str | None = None  # 可选：继续已有对话

class RunArtifacts(BaseModel):
    route_agent_id: str | None      # 路由选中的 Agent ID
    route_agent_name: str | None    # 路由选中的 Agent 名称
    route_reason: str | None        # 路由理由
    specialist_answer: str | None   # 专家原始回答
    final_answer: str | None        # Finalizer 合成后的最终回答

class WorkflowRunResponse(BaseModel):
    workflow_id: str
    user_input: str
    assistant_message: str          # 最终响应文本
    trace: list[TraceEvent]         # 完整执行 Trace
    graph: WorkflowGraph            # 工作流图结构
    artifacts: RunArtifacts         # 中间产物
    conversation_id: str | None     # 关联的对话 ID
```

### 3.10 对话与消息

```python
class ConversationCreate(BaseModel):
    workflow_id: str                # 绑定到哪个工作流

class Conversation(ConversationCreate):
    id: str                         # 格式: conv_{8位hex}
    title: str | None = None        # 自动生成（用户消息前50字符）
    created_at: str
    updated_at: str

class Message(BaseModel):
    id: str                         # 格式: msg_{8位hex}
    conversation_id: str
    role: str                       # "user" | "assistant"
    content: str
    agent_name: str | None = None   # 如果是 assistant 消息，记录哪个 agent
    created_at: str

class ConversationDetail(Conversation):
    messages: list[Message] = []    # 按时间正序排列
```

### 3.11 应用设置

```python
class ModelProfile(BaseModel):
    id: str                         # 配置文件 ID
    provider: str = "custom"        # 供应商标签
    name: str = "Default"           # 人类可读名称
    api_key: str = ""               # API Key
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"      # 模型名称

class EnvVarEntry(BaseModel):
    key: str                        # 环境变量名
    value: str = ""                 # 环境变量值

class AppSettings(BaseModel):
    model_profiles: list[ModelProfile] = []
    active_model_profile_id: str | None = None  # 当前激活的配置组
    env_vars: list[EnvVarEntry] = []
    env_path: str = ""              # .env 文件路径
```

---

## 4. 数据库表结构

### 4.1 agents 表

```sql
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    system_prompt TEXT NOT NULL,
    model TEXT,
    skill_ids TEXT DEFAULT '[]',           -- JSON 数组字符串
    builtin_capabilities TEXT DEFAULT '[]', -- JSON 数组字符串
    mcp_server_ids TEXT DEFAULT '[]',       -- JSON 数组字符串
    model_profile_id TEXT,
    created_at TEXT NOT NULL
)
```

### 4.2 workflows 表

```sql
CREATE TABLE IF NOT EXISTS workflows (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,                     -- WorkflowType 之一
    specialist_agent_ids TEXT DEFAULT '[]',  -- JSON 数组
    router_prompt TEXT,
    finalizer_enabled INTEGER DEFAULT 1,
    created_at TEXT NOT NULL
)
```

### 4.3 skills 表

```sql
CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    instruction TEXT,
    source_provider TEXT,                   -- "skillhub" 或 NULL
    source_skill_id TEXT,
    local_path TEXT,
    tool TEXT,                              -- JSON 格式工具配置
    created_at TEXT
)
```

### 4.4 mcp_servers 表

```sql
CREATE TABLE IF NOT EXISTS mcp_servers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    config TEXT NOT NULL,                   -- JSON 格式 MCPServerConfig
    created_at TEXT NOT NULL
)
```

### 4.5 conversations 表

```sql
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    workflow_id TEXT NOT NULL,
    title TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
```

### 4.6 messages 表

```sql
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,                     -- "user" | "assistant"
    content TEXT NOT NULL,
    agent_name TEXT,
    created_at TEXT NOT NULL
)
```

### 4.7 app_settings 表

```sql
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT                              -- JSON 格式值
)
```

### 4.8 关键查询

```python
# Agent 引用检查（删除前）
agents = store.list_agents()
used_by = [a for a in agents if skill_id in (a.skill_ids or [])]    # Skill
used_by = [a for a in agents if server_id in (a.mcp_server_ids or [])]  # MCP

# Workflow 引用检查
usage = store.agent_usage_workflows(agent_id)  # 检查 Agent 是否被工作流引用
```

---

## 5. API 端点完整手册

### 5.1 健康检查

| 方法 | 路径 | 请求 | 响应 |
|------|------|------|------|
| `GET` | `/api/health` | — | `{"status": "ok"}` |

### 5.2 应用设置

| 方法 | 路径 | 请求 Body | 响应 |
|------|------|-----------|------|
| `GET` | `/api/settings` | — | `AppSettings`（含 `model_profiles`, `env_vars`, `env_path`） |
| `PUT` | `/api/settings` | `AppSettings` | `AppSettings` |

**副作用：** `PUT /api/settings` 会调用 `llm_gateway.refresh_client()` 重建 OpenAI 客户端。

### 5.3 工作流模板

| 方法 | 路径 | 响应 |
|------|------|------|
| `GET` | `/api/workflow-templates` | `list[WorkflowTemplate]`（5种模板） |

### 5.4 Skills

| 方法 | 路径 | 请求 Body | 响应 | 错误 |
|------|------|-----------|------|------|
| `GET` | `/api/skills` | — | `list[SkillDefinition]`（含 `runtime_preflight` 预检信息） | — |
| `POST` | `/api/skills` | `SkillDefinitionCreate` | `SkillDefinition` | — |
| `DELETE` | `/api/skills/{skill_id}` | — | `{"deleted": bool}` | 404 不存在 / 409 仍被 Agent 引用 |
| `POST` | `/api/skills/{skill_id}/install` | — | `SkillInstallResponse` | 404 不存在 / 400 provider 不匹配 / 502 远端错误 / 409 无包文件 |
| `POST` | `/api/skills/sync` | `SkillSyncRequest{provider, query, limit}` | `SkillSyncResponse{provider, query, fetched, imported, updated}` | 400 provider 不支持 / 502 远端错误 |

### 5.5 Agents

| 方法 | 路径 | 请求 Body | 响应 | 验证逻辑 |
|------|------|-----------|------|----------|
| `GET` | `/api/agents` | — | `list[AgentDefinition]` | — |
| `POST` | `/api/agents` | `AgentDefinitionCreate` | `AgentDefinition` | 验证 `skill_ids` 和 `mcp_server_ids` 全部存在，否则 400 |
| `PUT` | `/api/agents/{agent_id}` | `AgentDefinitionUpdate` | `AgentDefinition` | 同上验证 + 404 不存在 |
| `DELETE` | `/api/agents/{agent_id}` | — | `{"deleted": bool}` | 检查是否被 Workflow 引用，是则 409 |

### 5.6 Workflows

| 方法 | 路径 | 请求 Body | 响应 | 验证逻辑 |
|------|------|-----------|------|----------|
| `GET` | `/api/workflows` | — | `list[WorkflowDefinition]` | — |
| `POST` | `/api/workflows` | `WorkflowDefinitionCreate` | `WorkflowDefinition` | 验证 `specialist_agent_ids` 存在 + 数量满足 `required_agent_count` |
| `PUT` | `/api/workflows/{workflow_id}` | `WorkflowDefinitionUpdate` | `WorkflowDefinition` | 同上验证 + 404 |
| `DELETE` | `/api/workflows/{workflow_id}` | — | `{"deleted": bool}` | 404 不存在 |
| `GET` | `/api/workflows/{workflow_id}/graph` | — | `WorkflowGraph` | 404 不存在 / 400 类型不支持 |

### 5.7 MCP Servers

| 方法 | 路径 | 请求 Body | 响应 | 错误 |
|------|------|-----------|------|------|
| `GET` | `/api/mcp-servers` | — | `list[MCPServerDefinition]` | — |
| `POST` | `/api/mcp-servers` | `MCPServerCreate` | `MCPServerDefinition` | — |
| `PUT` | `/api/mcp-servers/{server_id}` | `MCPServerUpdate` | `MCPServerDefinition` | 404 不存在 |
| `DELETE` | `/api/mcp-servers/{server_id}` | — | `{"deleted": bool}` | 404 不存在 / 409 仍被 Agent 引用 |

### 5.8 运行

| 方法 | 路径 | 请求 Body | 响应格式 |
|------|------|-----------|----------|
| `POST` | `/api/runs` | `WorkflowRunRequest{workflow_id, user_input, conversation_id?}` | `WorkflowRunResponse`（同步） |
| `POST` | `/api/runs/stream` | 同上 | SSE 流（4种事件类型） |

**SSE 事件类型：**
```
event: trace  → TraceEvent JSON  （实时追踪事件，多次推送）
event: final  → WorkflowRunResponse JSON（最终结果）
event: error  → {"message": "..."}（错误）
event: end    → {}（流结束标记）
```

**同步/流式共用逻辑：**
1. 若未提供 `conversation_id`，自动创建新 Conversation
2. 执行 `_dispatch_run()` → 按 workflow.type 路由到对应执行函数
3. 保存 user/assistant 两条 Message
4. 若 Conversation 无标题，取用户输入前50字符自动设置

### 5.9 对话

| 方法 | 路径 | 请求 | 响应 | 说明 |
|------|------|------|------|------|
| `GET` | `/api/conversations` | Query: `?workflow_id=xxx` | `list[Conversation]` | 可选按 workflow_id 筛选 |
| `POST` | `/api/conversations` | `ConversationCreate{workflow_id}` | `Conversation` | 验证 workflow 存在 |
| `GET` | `/api/conversations/{id}` | — | `ConversationDetail`（含 messages） | 404 不存在 |
| `DELETE` | `/api/conversations/{id}` | — | `{"deleted": bool}` | 404 不存在 |

---

## 6. 运行时引擎

### 6.1 LLMGateway 类

**全局单例：** `llm_gateway` 在模块级别实例化，所有工作流共享。

**核心属性：**
- `client: OpenAI | None` — 全局 OpenAI 客户端
- `api_configured: bool` — API 是否已配置

### 6.2 客户端管理

```python
refresh_client()          # 从 settings.OPENAI_API_KEY + OPENAI_BASE_URL 重建全局 client
_resolve_agent_client(agent)  # 返回 (OpenAI client, model_string)
                                # 若 agent 有 model_profile_id，创建独立客户端
```

**多 Provider 兼容：**
- 环境变量优先级：`OPENAI_API_KEY` → `LLM_API_KEY` → 按 provider 查找
- 自动 base_url 推断（`deepseek` → `https://api.deepseek.com/v1` 等）
- 每个 Agent 可绑定独立的 `model_profile_id`，运行时创建独立客户端

### 6.3 5个核心 LLM 操作方法

#### `route(user_input, agents) → tuple[str, str]`
- **输入：** 用户消息 + Agent 列表
- **输出：** `(agent_id, reason)`
- **回退：** 无 API 时使用关键词匹配（中英文关键词打分）
- **温度：** 0

#### `plan_tasks(user_input, max_tasks=4, force_multi=False, agents?) → tuple[list[str], str]`
- **输入：** 用户消息 + 可选 Agent 列表 + 最大任务数
- **输出：** `(任务字符串列表, "llm"/"rule")`
- **回退：** 规则拆解（分隔符 + 包含即视为多任务）
- **温度：** 0

#### `supervisor_review_decision(user_input, reports, cycle, max_cycles) → tuple[bool, str, str]`
- **输入：** 用户请求 + 近3次报告 + 当前循环/最大循环
- **输出：** `(should_continue, next_focus_task, reason)`
- **回退：** 循环数超限停止 / 基于关键词启发式继续
- **温度：** 0

#### `finalize(user_input, agent, specialist_answer) → str`
- **输入：** 用户请求 + Agent + 专家回答
- **输出：** 合成后的最终回答（6句话内）
- **回退：** 模板化拼接
- **温度：** 0.2

#### `run_agent(agent, user_input, history?, trace_hook?, final_response_instruction?, response_contract?) → str`
- **输入：** Agent + 用户消息 + 可选对话历史
- **输出：** 最终文本响应
- **流程：**
  1. `_compose_system_prompt(agent)` — 组装系统提示词
  2. `_get_executable_skills(enabled_skills)` — 获取可执行工具
  3. 启动 MCP 客户端 → 获取 tools → 合并到 executable_tools
  4. `_resolve_agent_client(agent)` — 获取专属客户端
  5. `_run_agent_with_tools()` — OpenAI tool-calling 循环
  6. finally: 停止所有 MCP 客户端

### 6.4 System Prompt 组装 (`_compose_system_prompt`)

```
[Agent 的 system_prompt]

（如果有 builtin_capabilities）
Enabled built-in capabilities:
- filesystem
Use built-in capabilities directly whenever they help inspect, read, or modify local files.

（如果有 Skills）
Available skills:
Review the skill descriptions below...
<available_skills>
  <skill>
    <name>{skill.name}</name>
    <description>{skill.description}</description>
    <location>/path/to/SKILL.md</location>
  </skill>
  ...
</available_skills>
```

### 6.5 Tool-calling 循环 (`_run_agent_with_tools`)

```
1. 构建 messages = [system_prompt] + [history] + [user_input]
2. 最多 4 次迭代：
   a. 调用 client.chat.completions.create(
        model=model,
        messages=messages,
        tools=formatted_tools,   # 所有工具的 OpenAI function 格式
        temperature=0.3,
        tool_choice="auto"
      )
   b. 若无 tool_calls → 返回文本（检查闲言）
   c. 执行每个 tool_call → _execute_tool() 分发
      ├── tool_kind == "builtin"  → _execute_builtin_tool()
      ├── tool_kind == "mcp"      → _execute_mcp_tool()
      └── tool_kind == "skill"    → _execute_local_skill_tool()
   d. 将 tool results 追加到 messages → 继续循环
3. 达到最大迭代 → 返回最终文本
```

### 6.6 工具执行分发 (`_execute_tool`)

```
_execute_tool(tool_entry, tool_call_id, tool_name, arguments, trace_hook)
  ├── 触发展 hook(tool_started)
  ├── 执行工具
  │   ├── builtin: _execute_builtin_tool(tool_name, arguments)
  │   │   ├── fs_list_roots      → list allowed roots
  │   │   ├── fs_search_paths    → glob search with filters
  │   │   ├── fs_list_directory  → list dir contents
  │   │   ├── fs_read_file       → read with line ranges
  │   │   ├── fs_write_file      → create/overwrite with preview
  │   │   ├── fs_append_file     → append content
  │   │   ├── fs_make_directory  → create dir
  │   │   ├── fs_delete_path     → delete file/dir
  │   │   └── fs_move_path       → move/rename
  │   ├── mcp: _execute_mcp_tool()
  │   │   └── client.call_tool(name, arguments) → 提取 text content
  │   └── skill: _execute_local_skill_tool()
  │       └── 自动准备环境(venv/npm) → subprocess 执行脚本
  ├── 触发 hook(tool_finished) 含 ok, duration_ms, generated_files
  └── 返回结果字符串
```

### 6.7 工具重试与修复机制

- **暂态故障检测：** 识别可重试的错误 vs 永久失败
- **退避重试：** 自动重试超时、连接错误等
- **工具屏蔽：** 重复失败后屏蔽该工具，给出信息性提示标记 `TOOL_EXECUTION_BLOCKED`
- **闲言检测 (`_answer_conflicts_with_tool_evidence`)：** 比对 LLM 输出的文件操作声明与实际工具执行结果
- **强制工具回答 (`_force_final_tool_answer`)：** 要求模型基于实际工具证据回答，禁止编造
- **缺失依赖检测：** 检查 Python/Node.js 是否安装，缺少 shell 依赖时自动下载

### 6.8 回退机制

所有 LLM 方法都有对应的 `_fallback_*` 版本，基于规则/关键词匹配，确保系统在无 API Key 时仍可演示（demo mode）。

---

## 7. MCP 客户端协议

### 7.1 MCPStdioClient 类

```python
class MCPStdioClient:
    def __init__(self, name, command, args, env)
    def start()    # Popen → initialize → tools/list
    def call_tool(name, arguments) → str
    def stop()     # 终止子进程 + shutdown 通知
    property tools: list[dict]   # 服务器注册的工具列表
    property ready: bool         # 是否初始化完成
```

### 7.2 协议细节

**传输：** JSON-RPC 2.0 over stdio, NDJSON 行分隔

**启动流程：**
```
1. subprocess.Popen([command, ...args], stdin=PIPE, stdout=PIPE, stderr=PIPE)
2. 发送 initialize 请求:
   {"jsonrpc":"2.0", "id":1, "method":"initialize",
    "params":{"protocolVersion":"0.1.0", "capabilities":{}, "clientInfo":{...}}}
3. 发送 initialized 通知:
   {"jsonrpc":"2.0", "method":"notifications/initialized", "params":{}}
4. 发送 tools/list 请求 → 获取服务器工具列表
```

**读者线程：** 独立后台线程读取 stdout 的 NDJSON 行，按 `id` 匹配响应到 `_pending` 字典，通过 `threading.Event` 通知等待者。

**超时：** 初始化 10 秒，工具调用 30 秒。

**Tool 发现到 OpenAI function 的转换：**
- 原始 MCP tool name → `mcp_{server_id前8位}_{tool_name}`（限48字符）
- MCP tool `inputSchema` → OpenAI function `parameters`
- `tool_kind: "mcp"` 标记用于后续 dispatch

**Tool 调用：**
```python
# OpenAI tool_call function_name = "mcp_7443d7e1_echo"
# → runtime 解析: mcp_server_id = "mcp_7443d7e1", mcp_tool_name = "echo"
# → client.call_tool("echo", arguments) → content[].text → 聚合返回
```

**停止流程：**
```
1. 发送 shutdown 通知
2. process.terminate() + wait(5s)
3. 如未退出：process.kill() + wait(3s)
```

---

## 8. Skills 系统完整链路

### 8.1 创建 Skill

```
前端 Form {name, description, instruction}
  → POST /api/skills
  → store.create_skill(payload)
    → 写入 skills 表（SQLite）
    → 写入 skill.json 到文件系统（backend/skills/{id}/skill.json）
    → 自动推断工具配置（scan run.js/run.py/run.sh）
```

### 8.2 双来源加载

```python
_skill_paths():
  bundled_skills_root   # 内置技能（随项目分发）
  + skills_root          # 用户创建技能
  → 扫描所有包含 skill.json 或 SKILL.md 的目录
  → SKILL.md 支持 Markdown frontmatter（YAML 元数据 + Markdown 指令体）
```

### 8.3 Agent 绑定 Skill

```
AgentManager.vue → 编辑 Agent → 多选下拉选中 Skills
  → emit("update-agent", {id, data: {skill_ids: [...]}})
  → App.vue handleUpdateAgent()
  → PUT /api/agents/{id} {skill_ids: [...]}
  → store.update_agent()
```

### 8.4 运行时使用 Skill

```
run_agent(agent, user_input)
  ├── _compose_system_prompt()
  │   └── 读取 agent.skill_ids → store.get_skills_by_ids()
  │   └── 将每个 skill 的 instruction 嵌入 system prompt
  │       <skill><name>...</name><description>...</description></skill>
  ├── _get_executable_skills()
  │   └── 过滤有 tool 配置的 skill
  │   └── 验证 local_path 存在、command 可运行
  │   └── 生成 OpenAI function 格式的工具定义
  └── tool-calling 循环中：
      └── _execute_local_skill_tool()
          ├── 自动准备环境:
          │   ├── Python: 创建 venv + pip install -r requirements.txt
          │   ├── Node.js: npm install
          │   └── Shell: 检查 jq / base64（Windows 自动下载）
          ├── 构建输入:
          │   ├── stdin_json → echo json | command
          │   └── stdin_lines → echo lines | command
          ├── subprocess.run(command, cwd=local_path, timeout)
          └── 返回 {stdout, stderr, generated_files}
```

### 8.5 Skill 从 SkillHub 安装

```
POST /api/skills/{id}/install
  → store.get_skill(id) → 检查 source_provider == "skillhub"
  → skillhub_client.fetch_skill_package(source_skill_id)
  → store.install_skill_package()
    → 写入 package_files 到 skills_root
    → 更新 DB 记录
  → 返回 SkillInstallResponse
```

### 8.6 Skill 从 SkillHub 同步

```
POST /api/skills/sync {provider: "skillhub", query: "...", limit: 40}
  → skillhub_client.fetch_skills(query, limit)
  → store.upsert_marketplace_skills(source_provider, skills)
  → 返回 {fetched, imported, updated}
```

### 8.7 Skill 删除

```
DELETE /api/skills/{id}
  → 检查是否被 Agent 引用 → 409 拒绝
  → store.delete_skill()
    → 删除 DB 记录
    → 删除 skill.json 所在目录
```

---

## 9. 5种工作流类型详解

### 9.1 Router Specialists（路由专家）

**图结构：** `START → Router → [Agent] → Finalizer(opt) → END`

**State 定义：**
```python
class RouterState(TypedDict, total=False):
    user_input: str
    selected_agent_id: str
    selected_agent_name: str
    route_reason: str
    specialist_answer: str
    assistant_message: str
```

**节点说明：**
- **Router Node →** `kind="logic"`：LLM 从可用 Agent 列表中选择最匹配的专家，返回 `agent_id|reason`
- **Agent Node →** `kind="agent"`：被选中的专家执行 `run_agent()`，生成专业回答
- **Finalizer Node →** `kind="final"`：将专家回答合成最终用户可读响应（可选）

**条件边：** Router → 根据 `selected_agent_id` 路由到对应 Agent 节点

**回退路由：** `fallback_route_keyword()` — 基于中英文关键词匹配
  - 架构/设计 → 设计师 , 代码/实现 → 工程师 , 需求/产品 → 产品经理

### 9.2 Planner Executor（规划执行）

**图结构：** `START → Planner Core → Plan Validator → Task Dispatcher → [Workers] → Synthesizer → END`

**State 定义：**
```python
class PlannerState(TypedDict, total=False):
    user_input: str
    tasks: list[str]
    task_results: list[dict]         # {task, agent_id, result}
    validator_result: str
    current_task_index: int
    assistant_message: str
```

**节点说明：**
- **Planner Core →** 调用 `plan_tasks()` 拆解任务，输出 JSON 任务数组
- **Plan Validator →** 检测是否需要重规划（多意图未拆解时回环到 Planner Core）
- **Task Dispatcher →** 按任务顺序分派到可用 Worker
- **Workers →** 每个 Worker 接收先前报告和 workspace 状态，执行子任务
- **Synthesizer →** 将所有 Worker 结果合成为统一回答

### 9.3 Supervisor Dynamic（动态监督）

**图结构：** `START → Supervisor Intake → Delegation Policy → [Workers] → Supervisor Review → (循环) → Finalizer → END`

**State 定义：**
```python
class SupervisorState(TypedDict, total=False):
    user_input: str
    reports: list[str]               # Worker 报告
    cycle: int
    max_cycles: int
    should_continue: bool
    next_focus_task: str
    supervisor_reason: str
    assistant_message: str
```

**节点说明：**
- **Supervisor Intake →** 估算最大循环数（基于输入复杂度和 Agent 数量）
- **Delegation Policy →** 选择下一个 Worker 并分配焦点任务
- **Supervisor Review →** LLM JSON 决策 `{"continue": bool, "next_focus_task": str}`
  - 条件：当前输出是否充分和连贯
  - 最多循环 `min(agent_count * 2, 8)` 次
  - 近3次报告传入 prompt 分析

### 9.4 Single Agent Chat（单 Agent 对话）

**图结构：** `START → Agent → Finalizer(opt) → END`

**State 定义：**
```python
class SingleAgentState(TypedDict, total=False):
    user_input: str
    specialist_answer: str
    assistant_message: str
```

**节点说明：**
- 最简结构，只有一个 Agent 节点
- 直接 LLM 对话，无路由/规划逻辑
- 可选 Finalizer 合成

### 9.5 Peer Handoff（同伴交接）

**图结构：** `START → First Owner Router → Peer Collaboration Zone (group) → Finalizer → END`

**State 定义：**
```python
class PeerHandoffState(TypedDict, total=False):
    user_input: str
    current_owner_id: str
    previous_owner_id: str
    current_owner_answer: str
    handoff_history: list[dict]       # [{from_id, to_id, reason, ...}]
    hop_count: int
    peer_status: str                  # active | blocked | complete
    assistant_message: str
```

**核心机制：**
- **结构化 JSON Actions：** `continue`, `handoff`, `review`, `complete`, `respond_user`, `block`
- **修复层 (`_repair_agent_action`)：** 自动修复无效的路由/action 响应
- **根完成审阅器：** 检查原始请求是否真正完成（非 Agent 自行声明完成）
- **Hop 计数限制：** 默认最大值，防止无限循环交接
- **工具结果追踪：** 防止虚假完成声明

---

## 10. 文件系统工具

### 10.1 9个内置工具

| 工具名 | 功能 | 关键参数 |
|--------|------|----------|
| `fs_list_roots` | 列出允许访问的根目录 | — |
| `fs_search_paths` | Glob 搜索文件/目录 | `query`, `base_path`, `recursive`, `include_hidden`, `max_results`, `path_type`, `max_depth` |
| `fs_list_directory` | 列出目录内容（含名/尺寸/类型） | `path` |
| `fs_read_file` | 读取文件内容 | `path`, `start_line`, `end_line` |
| `fs_write_file` | 创建/覆写文件（返回预览） | `path`, `content` |
| `fs_append_file` | 追加内容到文件 | `path`, `content` |
| `fs_make_directory` | 创建目录（含递归） | `path` |
| `fs_delete_path` | 删除文件/目录 | `path` |
| `fs_move_path` | 移动/重命名 | `source_path`, `destination_path` |

### 10.2 路径沙箱

- **Workspace Root 强制验证：** 所有路径操作前检查 `_is_in_allowed_roots()`
- **允许的根目录：** workspace root + Desktop + Downloads + Documents + Pictures + Videos + Music
- **环境变量控制：** `AGENT_FS_ALLOW_DESKTOP`, `AGENT_FS_ALLOW_USER_FOLDERS`, `AGENT_FS_ALLOWED_ROOTS`
- **路径别名：** `desktop` → `~/Desktop`, `下载` → `~/Downloads`, `文档` → `~/Documents` 等
- **隐藏文件过滤：** `include_hidden` 参数控制
- **搜索限制：** `max_results`（1-200），`max_depth`（0-20）

---

## 11. 前端架构

### 11.1 页面导航

```
App.vue (currentPage ref 驱动):
├── "overview"     → OverviewPage
├── "skills"       → SkillsPage
├── "mcp-services" → McpServicesPage
├── "agents"       → AgentsPage
├── "workflows"    → WorkflowsPage
├── "playground"   → PlaygroundPage
│                     ├── GraphViewer  (左栏)
│                     ├── ChatRunner   (中栏)
│                     └── TraceViewer  (右栏)
└── "settings"     → SettingsPage
```

### 11.2 组件 Props/Emits 数据流

```
App.vue
  │  refs: agents, skills, mcpServers, workflows, templates,
  │        conversations, chatMessages, selectedWorkflow,
  │        trace, graph, running, theme, locale
  │
  ├── SkillsPage
  │     props: {skills}
  │     emits: create-skill, delete-skill
  │
  ├── McpServicesPage
  │     props: {mcpServers}
  │     emits: create-mcp, update-mcp, delete-mcp
  │
  ├── AgentsPage
  │     props: {agents, skills, mcpServers}
  │     emits: create-agent, update-agent, delete-agent
  │     └── AgentManager
  │           props: {agents, skills, mcpServers}
  │           emits: create, update, delete
  │           功能: Agent CRUD 网格 + 编辑模态框
  │                 编辑模态框内含 Skills 多选下拉 + MCP 多选下拉
  │
  ├── WorkflowsPage
  │     props: {workflows, agents, templates}
  │     emits: create-workflow, update-workflow, delete-workflow
  │     └── WorkflowManager
  │           props: {workflows, agents, templates}
  │           emits: create, update, delete
  │           功能: 表单含 type 选择器 + Agent 多选 + Finalizer 开关
  │
  ├── PlaygroundPage
  │     props: {workflows, agents, selectedWorkflow, conversations,
  │             chatMessages, trace, graph, running}
  │     emits: run, select-workflow, select-conversation,
  │           create-conversation, delete-conversation,
  │           clear-chat
  │     ├── GraphViewer — SVG 节点+边渲染，activeNodeId 高亮
  │     ├── ChatRunner  — 消息列表 + Markdown 渲染 + 输入框
  │     └── TraceViewer — Trace 事件时间线 + 展开/折叠
  │
  └── SettingsPage
        props: {settings}
        emits: save-settings
```

### 11.3 API 客户端 (api.js)

```javascript
// 基础请求
request(path, options) → fetch → 错误解析 → response.json()

// 25个 API 函数
fetchTemplates, fetchAppSettings, updateAppSettings
fetchSkills, createSkill, syncSkills, installSkill, deleteSkill
fetchAgents, createAgent, updateAgent, deleteAgent
fetchWorkflows, createWorkflow, updateWorkflow, deleteWorkflow
fetchWorkflowGraph
runWorkflow, runWorkflowStream      // SSE 流式调用
fetchConversations, createConversation, fetchConversation, deleteConversation
fetchMcpServers, createMcpServer, updateMcpServer, deleteMcpServer
```

**SSE 流式调用细节：**
```javascript
runWorkflowStream(payload, { onTrace, onFinal, onError, onEnd, signal })
  → fetch("/api/runs/stream")
  → response.body.getReader() + TextDecoder
  → 解析 SSE frame (event + data 行)
  → parseSseFrame() 处理 event/data 分离
  → 按事件类型回调：trace → onTrace, final → onFinal, error → onError
```

**API Base URL 解析：**
1. `globalThis.__AGENT_PLAYGROUND_CONFIG__.apiBaseUrl`（运行时注入）
2. `import.meta.env.VITE_API_BASE_URL`（Vite 环境变量）
3. 空字符串（同源代理）

### 11.4 多选下拉组件模式

AgentManager.vue 中实现了可复用的多选下拉模式：

```html
<div class="multi-select-wrapper">
  <button class="multi-select-trigger" @click="toggle">
    <span class="multi-select-label">{{ label }}</span>
    <ChevronDown :class="{ open }" />
  </button>
  <div v-if="open" class="multi-select-panel">
    <label v-for="item in items" class="multi-select-option">
      <input type="checkbox" :checked="isSelected(item.id)"
             @change="toggleSelection(item.id)" />
      <icon :size="14" /><span>{{ item.name }}</span>
    </label>
  </div>
</div>
```

**关闭行为：** 点击模态框主体触发 `closeDropdowns()`，点击下拉面板内部阻止冒泡 `@click.stop`。

### 11.5 图表可视化（GraphViewer.vue）

- 使用原生 SVG 渲染（无第三方图表库）
- 节点按 `kind` 着色：start=绿色, agent=蓝/紫/橙等6色循环, logic=灰色, final=琥珀色, end=绿色, group=虚线边框
- 运行时高亮：当前活跃节点 `activeNodeId` 应用脉动动画
- 条件边用不同样式（虚线/实线/标签）
- 支持 agent 头像图标（BrainCircuit, Code, Palette 等）

---

## 12. 国际化与主题系统

### 12.1 i18n 实现

```javascript
// i18n.js
createUiI18n()
  → locale (ref)          // "zh-CN" | "en-US"
  → dict (computed)        // messages[locale]
  → setLocale(next)        // 更新 locale + localStorage
  → t(path, vars)          // 点路径查找 + {var} 插值
  → workflowTypeLabel(type) // 工作流类型翻译（含回退）
  → workflowTypeDesc(type)
```

**使用方式：**
```javascript
const { t } = inject(I18N_KEY);
t("nav.agents")           // "Agents" / "智能体"
t("workflow.requiresAtLeast", { count: 3 })  // "至少需要 3 个 Agent"
```

**持久化：** `localStorage.setItem("ui-locale", locale)`

### 12.2 主题切换

```html
<html data-theme="dark">  <!-- 暗色模式 -->
<html data-theme="light"> <!-- 或属性不存在为亮色 -->
```

**CSS 变量体系：**
```css
:root {
  --bg-primary, --bg-secondary, --bg-card, --bg-card-hover, --bg-input
  --text-primary, --text-secondary, --text-muted
  --border-color, --border-color-focus
  --color-primary, --color-primary-light
  --border-radius-sm, --border-radius-md
  --font-sans, --font-mono
  ...
}

[data-theme="dark"] {
  /* 反转所有颜色 */
}
```

**持久化：** `localStorage.setItem("ui-theme", theme)`

### 12.3 Agent 主题色

6个循环使用的 CSS 类：
```
agent-theme-blue    agent-theme-violet    agent-theme-green
agent-theme-orange  agent-theme-rose      agent-theme-indigo
```

---

## 13. 工作流执行完整链路

### 13.1 同步执行流程

```
POST /api/runs {workflow_id, user_input}

1. 验证 workflow 存在
2. 创建 Conversation（若未提供 conversation_id）
3. _dispatch_run(workflow, user_input, conversation_id, on_event=None)
   ├── router_specialists → run_router_specialists()
   ├── planner_executor   → run_planner_executor()
   ├── supervisor_dynamic → run_supervisor_dynamic()
   ├── single_agent_chat  → run_single_agent_chat()
   └── peer_handoff       → run_peer_handoff()

4. 工作流内部：
   ├── 构建 StateGraph
   ├── 注册节点（Router/Agent/Finalizer 等）
   ├── 定义边（普通边 + 条件边）
   ├── 编译 graph
   ├── graph.invoke({"user_input": "..."})  → 最终 state
   └── 收集 trace events

5. 保存 User Message + Assistant Message
6. 自动设置 Conversation 标题
7. 返回 WorkflowRunResponse（含 trace, graph, artifacts）
```

### 13.2 SSE 流式流程

```
POST /api/runs/stream {workflow_id, user_input}

1-3. 同上

4. 创建 threading.Thread 执行 worker():
   ├── 在工作流每个节点 push trace event → stream_queue.put("trace", ...)
   ├── 完成后 → stream_queue.put("final", result_dict)
   ├── 异常 → stream_queue.put("error", {message})
   └── 最后 → stream_queue.put("end", None)

5. event_stream() 从 queue 取事件 → 格式化 SSE
   yield "event: trace\ndata: {json}\n\n"
   yield "event: final\ndata: {json}\n\n"
   yield "event: end\ndata: {}\n\n"

6. StreamingResponse(content=event_stream(), media_type="text/event-stream")
```

### 13.3 前端 SSE 消费

```
runWorkflowStream(payload, {onTrace, onFinal, onError, onEnd, signal})

1. fetch → response.body.getReader()
2. 循环 read() → buffer 累积 → 按 \n\n 分割
3. parseSseFrame(frame)
   ├── event: "trace" → onTrace(parsed.data)
   │   ├── GraphViewer: 高亮 active node
   │   ├── ChatRunner: 无变化（等待最终消息）
   │   └── TraceViewer: 追加 Trace 条目
   ├── event: "final" → onFinal(parsed.data)
   │   ├── GraphViewer: 取消全部高亮
   │   ├── ChatRunner: 追加助手消息（Markdown 渲染）
   │   └── TraceViewer: 追加最终事件
   ├── event: "error" → onError(parsed.data)
   └── 流结束 → onEnd()
```

---

## 14. 种子数据

### 14.1 种子创建时机

```python
# main.py
@app.on_event("startup")
def on_startup():
    store.seed_defaults()  # 增量创建，不覆盖已有数据
```

### 14.2 5个默认 Skills

| 名称 | 用途 |
|------|------|
| Structured Reasoning | 分步解决复杂问题 |
| Code Review | 代码审查（安全、正确、性能） |
| Teaching Mode | 教学解释模式（why → 直觉 → 示例 → 常见误解） |
| Risk Review | 项目风险识别与缓解 |
| Find Skills | 引导用户到 SkillHub 发现技能 |

### 14.3 3个默认 MCP Servers

| 名称 | Command | 说明 |
|------|---------|------|
| Test Echo MCP | `python test_mcp_server.py` | 测试用 echo/hello 工具 |
| Filesystem MCP | `npx -y @modelcontextprotocol/server-filesystem .` | 官方文件系统 MCP |
| Fetch MCP | `npx -y @modelcontextprotocol/server-fetch` | 官方 HTTP 抓取 MCP |

### 14.4 3个默认 Agents

| 名称 | 角色 | 绑定 Skills |
|------|------|-------------|
| 产品经理 | 需求澄清、优先级、验收标准 | Structured Reasoning |
| 设计师 | 信息架构、交互流程、视觉方向 | Structured Reasoning + Teaching Mode |
| 工程师 | 技术方案、代码实现、风险提示 | Structured Reasoning + Risk Review |

---

## 15. 配置系统

### 15.1 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `AGENT_PLAYGROUND_HOST` | 服务监听地址 | `127.0.0.1` |
| `AGENT_PLAYGROUND_PORT` | 服务监听端口 | `8011` |
| `OPENAI_API_KEY` | LLM API Key | — |
| `LLM_API_KEY` | 通用 LLM API Key（回退） | — |
| `OPENAI_BASE_URL` | LLM Base URL | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | 默认模型名 | `gpt-4o-mini` |
| `LLM_BASE_URL` | 通用 Base URL（回退） | — |
| `AGENT_FS_ALLOW_DESKTOP` | 允许访问桌面 | `"1"` |
| `AGENT_FS_ALLOW_USER_FOLDERS` | 允许访问用户文件夹 | `"1"` |
| `AGENT_FS_ALLOWED_ROOTS` | 额外允许的根目录（分号分隔） | — |

### 15.2 settings.json

```json
{
  "model_profiles": [
    {
      "id": "profile_xxx",
      "provider": "custom",
      "name": "Kimi",
      "api_key": "",
      "base_url": "https://api.moonshot.cn/v1",
      "model": "moonshot-v1-8k"
    }
  ],
  "active_model_profile_id": null,
  "env_vars": []
}
```

### 15.3 .env 文件

标准的 `KEY=VALUE` 格式，通过 `python-dotenv` 加载。

---

## 16. 关键设计决策

1. **文件系统为基础的 Skill 系统** — Skill 是自包含的可执行包（含工具脚本），不仅是 prompt 模板
2. **前端无 Router/Pinia** — 所有状态在 App.vue，通过 props/emits 传递 — 简单但适合此规模
3. **SSE + 同步回退** — 优先 SSE 流式体验，失败回退到同步 POST
4. **JSON-RPC 2.0 MCP 协议** — 纯 stdio + NDJSON 传输，无额外网络依赖，线程安全
5. **多 Provider 兼容** — 任何 OpenAI-compatible API 都可用（DeepSeek, zhipu, Kimi, moonshot 等）
6. **Agent 级别模型配置** — 同一工作流中不同 Agent 可用不同 LLM（通过 model_profile_id）
7. **文件系统沙箱** — 严格 workspace root 验证 + 路径别名 + 环境变量控制, 多层安全
8. **增量种子** — 服务重启不覆盖用户数据，只补充缺失的模板
9. **Conversation 绑定 Workflow** — 非全局对话，每个工作流有独立的会话历史
10. **LangGraph 适配层** — 工作流定义与执行引擎解耦，通过 `langgraph_adapter.py` 转换
11. **全面的回退体系** — 所有 LLM 调用都有关键词/规则回退，无 API Key 也可演示
12. **工具执行安全** — 子进程隔离、超时控制、依赖自动安装、失败自动屏蔽
13. **闲言检测** — 当 LLM 编造文件操作声明时自动检测并强制基于工具证据回答
