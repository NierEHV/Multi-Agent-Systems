# Multi-Agent Playground

![](https://jyunpan.oss-cn-beijing.aliyuncs.com/github/0.png)
![](https://jyunpan.oss-cn-beijing.aliyuncs.com/github/1.png)


## 项目结构

```
Multi-Agent-Systems/
├── backend/                    # Python FastAPI 后端
│   ├── app/
│   │   ├── domain/             # 数据层 — 按实体拆分的仓库（agent / workflow / skill / mcp / conversation / settings）
│   │   ├── core/               # 运行时引擎 — gateway / llm_ops / tool_builtin / tool_skill / tool_mcp / tool_retry / prompts
│   │   ├── workflows/          # 5 种 LangGraph 工作流（registry + base 公用模块）
│   │   ├── routes.py           # FastAPI 路由（通过 WorkflowRegistry 统一调度）
│   │   ├── dependencies.py     # FastAPI Depends() 依赖注入
│   │   ├── store.py            # 数据门面层（委托 domain/ 中各仓库）
│   │   └── schemas.py          # Pydantic 模型
│   ├── tests/                  # 207 个 pytest 测试（15 个测试文件）
│   ├── skills/                 # 已安装的技能
│   └── requirements.txt
├── frontend/                   # Vue 3 前端
│   └── src/
│       ├── router/             # Vue Router（7 条路由，hash 模式）
│       ├── stores/             # Pinia 状态管理（7 个 store）
│       ├── pages/              # 页面组件（含 RouterView）
│       ├── components/         # 共享组件（AppSidebar 等）
│       └── App.vue             # 根组件（i18n provide + RouterView）
├── desktop/                    # Electron 桌面端打包
└── .env                        # 根目录配置文件（后端从这里读取配置）
```

## 快速开始

### 1. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，至少需要设置：

```
OPENAI_API_KEY=sk-...
```

### 2. 后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. 前端

```bash
cd frontend
npm install
```

## 启动服务

**后端**（端口 8011）：

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8011 --reload
```

**前端**（代理到 `http://127.0.0.1:8011`）：

```bash
cd frontend
npm run dev
```

## 工作流类型

| 类型 | 说明                          |
|------|-----------------------------|
| `single_agent_chat` | 单智能体对话，可选最终合成器              |
| `router_specialists` | 路由器选择最佳专家智能体                |
| `planner_executor` | 规划器 → 验证器 → 分发器 → 执行器 → 合成器 |
| `supervisor_dynamic` | 监督者动态分配任务，多轮审查              |
| `peer_handoff` | 智能体相互交接，含修复层和跳数追踪           |

## 测试

```bash
cd backend
source .venv/bin/activate
python -m pytest tests/ -v
```

当前共 207 个测试，覆盖：
- 数据仓库 CRUD（agent / workflow / skill / mcp / conversation / settings）
- 工具链（builtin / skill / mcp / registry）
- 文件系统沙箱与路径解析
- LLM 操作（路由、规划、审查、fallback）
- FastAPI 路由集成测试

## 桌面端打包

将应用打包成独立的 Electron 桌面端（后端通过 PyInstaller 打包）。

前置条件：

```bash
# 在后端 venv 中安装 PyInstaller
cd backend
source .venv/bin/activate
pip install -r requirements-desktop.txt
```

**macOS**（本地未签名构建）：

```bash
cd desktop
npm install
npm run dist:mac
```

**macOS**（签名发布构建）：

```bash
cd desktop
npm run dist:mac:signed
```

**Windows**：

```bash
cd desktop
npm install
npm run dist:win
```

构建产物输出到 `desktop/release/`。

## 注意事项
- 技能（Skills）存放在 `backend/skills/`
- SQLite 数据库位于 `backend/data/playground.db`
