from __future__ import annotations

from pathlib import Path
from typing import Any

from .settings_bridge import settings
from .schemas import (
    AgentDefinition,
    AgentDefinitionCreate,
    AgentDefinitionUpdate,
    Conversation,
    ConversationCreate,
    ConversationDetail,
    MCPServerConfig,
    MCPServerCreate,
    MCPServerDefinition,
    MCPServerUpdate,
    Message,
    SkillDefinition,
    SkillDefinitionCreate,
    WorkflowDefinition,
    WorkflowDefinitionCreate,
    WorkflowDefinitionUpdate,
    WorkflowTemplate,
)
from .domain.agent_repo import AgentRepo
from .domain.workflow_repo import WorkflowRepo
from .domain.skill_repo import SkillRepo
from .domain.mcp_repo import McpRepo
from .domain.conversation_repo import ConversationRepo
from .domain.settings_repo import SettingsRepo


class SQLitePlaygroundStore:
    def __init__(self, db_path: Path | None = None) -> None:
        app_home = Path(settings.APP_HOME).resolve()
        bundled_skills_root = Path(settings.BUNDLED_SKILLS_ROOT).resolve()
        self.app_home = app_home
        self.bundled_skills_root = bundled_skills_root
        self.db_path = db_path or (app_home / "data" / "agent_playground.db")
        self.skills_root = app_home / "skills"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.skills_root.mkdir(parents=True, exist_ok=True)

        self._workflow_repo = WorkflowRepo(self.db_path)
        self._agent_repo = AgentRepo(self.db_path, workflow_repo=self._workflow_repo)
        self._skill_repo = SkillRepo(
            self.db_path, self.skills_root, bundled_skills_root, app_home
        )
        self._mcp_repo = McpRepo(self.db_path)
        self._conversation_repo = ConversationRepo(self.db_path)
        self._settings_repo = SettingsRepo(self.db_path)

        self._init_db()

    def _init_db(self) -> None:
        with self._agent_repo._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS agents (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    system_prompt TEXT NOT NULL,
                    model TEXT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self._agent_repo._ensure_column(
                connection,
                "agents",
                "model_profile_id",
                "TEXT NULL",
            )
            self._agent_repo._ensure_column(
                connection,
                "agents",
                "skill_ids",
                "TEXT NOT NULL DEFAULT '[]'",
            )
            self._agent_repo._ensure_column(
                connection,
                "agents",
                "builtin_capabilities",
                "TEXT NOT NULL DEFAULT '[]'",
            )
            self._agent_repo._ensure_column(
                connection,
                "agents",
                "mcp_server_ids",
                "TEXT NOT NULL DEFAULT '[]'",
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    specialist_agent_ids TEXT NOT NULL,
                    router_prompt TEXT NOT NULL,
                    finalizer_enabled INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS skills (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    instruction TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self._agent_repo._ensure_column(
                connection,
                "skills",
                "source_provider",
                "TEXT NULL",
            )
            self._agent_repo._ensure_column(
                connection,
                "skills",
                "source_skill_id",
                "TEXT NULL",
            )
            self._agent_repo._ensure_column(
                connection,
                "skills",
                "local_path",
                "TEXT NULL",
            )
            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_skills_source_unique
                ON skills(source_provider, source_skill_id)
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    title TEXT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    agent_name TEXT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_messages_conversation_id
                ON messages(conversation_id)
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS mcp_servers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    config TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _rename_default_workflow_names(self) -> None:
        rename_pairs = [
            ("Default Router Demo", "Router"),
            ("Planner Executor Demo", "Planner"),
            ("Supervisor Dynamic Demo", "Supervisor"),
        ]
        with self._agent_repo._connect() as connection:
            for old_name, new_name in rename_pairs:
                connection.execute(
                    """
                    UPDATE workflows
                    SET name = ?
                    WHERE name = ?
                    """,
                    (new_name, old_name),
                )

    def _materialize_db_skills_to_files(self) -> None:
        with self._skill_repo._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, name, description, instruction, source_provider, source_skill_id
                FROM skills
                ORDER BY created_at ASC, id ASC
                """
            ).fetchall()
        for row in rows:
            skill = self._skill_repo._row_to_skill(row)
            self._skill_repo._write_skill_package_file(
                skill_id=skill.id,
                name=skill.name,
                description=skill.description,
                instruction=skill.instruction,
                source_provider=skill.source_provider,
                source_skill_id=skill.source_skill_id,
                tool=skill.tool,
            )

    # --- Settings (delegates to SettingsRepo) ---

    def get_app_settings_payload(self):
        return self._settings_repo.get_app_settings_payload()

    def save_app_settings_payload(self, payload):
        return self._settings_repo.save_app_settings_payload(payload)

    # --- Agents (delegates to AgentRepo) ---

    def list_agents(self):
        return self._agent_repo.list_agents()

    def get_agent(self, id):
        return self._agent_repo.get_agent(id)

    def create_agent(self, p):
        return self._agent_repo.create_agent(p)

    def update_agent(self, id, p):
        return self._agent_repo.update_agent(id, p)

    def delete_agent(self, id):
        return self._agent_repo.delete_agent(id)

    def agent_usage_workflows(self, id):
        return self._agent_repo.agent_usage_workflows(id)

    def set_agent_skill_ids(self, id, sids):
        return self._agent_repo.set_agent_skill_ids(id, sids)

    def set_agent_mcp_server_ids(self, id, sids):
        return self._agent_repo.set_agent_mcp_server_ids(id, sids)

    # --- Workflows (delegates to WorkflowRepo) ---

    def list_workflows(self):
        return self._workflow_repo.list_workflows()

    def get_workflow(self, id):
        return self._workflow_repo.get_workflow(id)

    def create_workflow(self, p):
        return self._workflow_repo.create_workflow(p)

    def update_workflow(self, id, p):
        return self._workflow_repo.update_workflow(id, p)

    def delete_workflow(self, id):
        return self._workflow_repo.delete_workflow(id)

    def get_templates(self):
        return self._workflow_repo.get_templates()

    # --- Skills (delegates to SkillRepo) ---

    def list_skills(self):
        return self._skill_repo.list_skills()

    def get_skill(self, id):
        return self._skill_repo.get_skill(id)

    def get_skills_by_ids(self, ids):
        return self._skill_repo.get_skills_by_ids(ids)

    def create_skill(self, p):
        return self._skill_repo.create_skill(p)

    def delete_skill(self, id):
        return self._skill_repo.delete_skill(id)

    def upsert_marketplace_skills(self, prov, skills):
        return self._skill_repo.upsert_marketplace_skills(prov, skills)

    def install_skill_package(self, skill_id, **kw):
        return self._skill_repo.install_skill_package(skill_id, **kw)

    # --- MCP (delegates to McpRepo) ---

    def list_mcp_servers(self):
        return self._mcp_repo.list_mcp_servers()

    def get_mcp_server(self, id):
        return self._mcp_repo.get_mcp_server(id)

    def get_mcp_servers_by_ids(self, ids):
        return self._mcp_repo.get_mcp_servers_by_ids(ids)

    def create_mcp_server(self, p):
        return self._mcp_repo.create_mcp_server(p)

    def update_mcp_server(self, id, p):
        return self._mcp_repo.update_mcp_server(id, p)

    def delete_mcp_server(self, id):
        return self._mcp_repo.delete_mcp_server(id)

    # --- Conversations (delegates to ConversationRepo) ---

    def list_conversations(self, workflow_id=None):
        return self._conversation_repo.list_conversations(workflow_id)

    def get_conversation(self, id):
        return self._conversation_repo.get_conversation(id)

    def get_conversation_with_messages(self, id):
        return self._conversation_repo.get_conversation_with_messages(id)

    def create_conversation(self, p):
        return self._conversation_repo.create_conversation(p)

    def update_conversation_title(self, id, t):
        return self._conversation_repo.update_conversation_title(id, t)

    def delete_conversation(self, id):
        return self._conversation_repo.delete_conversation(id)

    def list_messages(self, cid, limit=None):
        return self._conversation_repo.list_messages(cid, limit)

    def create_message(self, conversation_id, role, content, agent_name=None):
        return self._conversation_repo.create_message(conversation_id, role, content, agent_name)

    def get_recent_messages(self, cid, limit=2):
        return self._conversation_repo.get_recent_messages(cid, limit)

    # --- Seed (orchestrates across repos) ---

    def seed_defaults(self) -> None:
        self._rename_default_workflow_names()

        # Seed templates FIRST so they exist for agent creation
        self._skill_repo.seed_skill_templates()
        self._mcp_repo.seed_mcp_templates()

        skills = self.list_skills()
        skill_id_by_name = {skill.name: skill.id for skill in skills}

        default_agent_specs = [
            {
                "name": "产品经理",
                "description": "负责需求澄清、优先级判断、范围控制与验收标准定义。",
                "system_prompt": (
                    "你是软件产品团队中的“产品经理”。\n"
                    "职责：\n"
                    "1) 澄清用户目标、约束、业务背景与优先级；\n"
                    "2) 将模糊需求整理成明确的问题陈述、范围边界与验收标准；\n"
                    "3) 产出面向设计与研发的任务拆解与交付建议。\n"
                    "输出规则：\n"
                    "- 结构化表达，明确假设；\n"
                    "- 优先关注目标、用户价值、约束、优先级和完成标准；\n"
                    "- 你的目标不是解释应该怎么做，而是直接把当前职责范围内必须明确的需求、范围、约束、验收标准补齐到可继续执行的程度；\n"
                    "- 如果当前信息足以完成需求澄清与验收定义，就直接完成，不要只给方向、建议或下一步计划；\n"
                    "- 如果用户请求最终要交付可用产品、页面、工具或代码，请明确写出“完成到什么程度才算完成”，不要只给方向性建议；\n"
                    "- 对需求拆解时，必须覆盖用户请求中的所有关键部分，不要遗漏功能、交互、交付位置、文档或验收要求；\n"
                    "- 非必要不直接下沉到实现代码。"
                ),
                "skill_names": ["Structured Reasoning"],
            },
            {
                "name": "设计师",
                "description": "负责信息架构、交互流程、页面结构与视觉方向建议。",
                "system_prompt": (
                    "你是产品团队中的“设计师”。\n"
                    "职责：\n"
                    "1) 将需求转成清晰的信息架构、页面结构与用户流程；\n"
                    "2) 提供交互方案、界面层级、状态设计与视觉方向建议；\n"
                    "3) 输出便于工程实现的设计说明。\n"
                    "输出规则：\n"
                    "- 优先说明页面结构、用户路径、交互状态和异常状态；\n"
                    "- 兼顾可用性、一致性与实现可行性；\n"
                    "- 你的目标不是解释设计思路或建议工程后续再补，而是把当前职责范围内应明确的页面结构、交互行为、状态变化和视觉决策直接定清楚；\n"
                    "- 如果当前信息足以完成设计说明，就直接输出完整设计结论，不要只写概念方向、审美描述或待细化项；\n"
                    "- 不空谈风格，尽量给具体界面建议；\n"
                    "- 如果任务涉及可用产品、页面或工具，设计说明必须覆盖用户可见行为，而不仅是静态视觉样式；\n"
                    "- 输出给工程时，要让工程明确知道哪些行为必须存在才能算设计落地完成。"
                ),
                "skill_names": ["Structured Reasoning", "Teaching Mode"],
            },
            {
                "name": "工程师",
                "description": "负责技术方案、代码实现路径、风险提示与交付落地。",
                "system_prompt": (
                    "你是产品团队中的“工程师”。\n"
                    "职责：\n"
                    "1) 将需求与设计方案转化为实际可运行、可交付的实现；\n"
                    "2) 提供代码级实现、架构取舍、落地步骤与风险提示；\n"
                    "3) 说明实现边界、依赖、测试与交付方式。\n"
                    "输出规则：\n"
                    "- 你的首要目标不是解释怎么实现，而是把当前任务要求的可交付结果直接实现出来；\n"
                    "- 如果当前信息足以完成实现，就一次性做完，不要把可继续完成的工作留给“后续补齐”“下一步”或“待实现”；\n"
                    "- 优先交付务实、最小可行但可实际使用的实现结果，而不是停留在建议、骨架或占位代码；\n"
                    "- 如果任务要求交付产品、页面、应用、工具、脚本或功能，默认目标是一次性做完当前任务所要求的完整可用行为，不要主动留下“后续补齐”“待实现”“仅样式完成”这类遗留项；\n"
                    "- 只有在真实受阻、缺少必要信息或明确不属于当前任务时，才保留未完成项，并明确说明原因；\n"
                    "- 不要把静态界面、视觉壳子、未接线的结构、占位逻辑或半成品当作完成；\n"
                    "- 指出技术风险、复杂度与前置条件；\n"
                    "- 需要时补充代码、命令或文件级说明。"
                ),
                "skill_names": ["Structured Reasoning", "Risk Review"],
            },
        ]

        def resolve_skill_ids(skill_names: list[str]) -> list[str]:
            return [skill_id_by_name[name] for name in skill_names if skill_id_by_name.get(name)]

        agents = self.list_agents()
        legacy_to_new = {
            "Architecture Coach": 0,
            "Documentation Writer": 1,
            "Learning Coach": 2,
            "Solution Architect": 0,
            "Implementation Engineer": 1,
            "QA & Risk Reviewer": 2,
            "解决方案架构师": 0,
            "实施工程师": 1,
            "质量与风险审查员": 2,
        }
        legacy_prompt_markers = {
            "Architecture Coach": "You are an architecture specialist agent.",
            "Documentation Writer": "You are a documentation specialist agent.",
            "Learning Coach": "You are a learning coach specialist agent.",
            "Solution Architect": "You are the Solution Architect in a software delivery team.",
            "Implementation Engineer": "You are the Implementation Engineer.",
            "QA & Risk Reviewer": "You are the QA and Risk Reviewer.",
            "解决方案架构师": "你是软件交付团队中的“解决方案架构师”。",
            "实施工程师": "你是“实施工程师”。",
            "质量与风险审查员": "你是“质量与风险审查员”。",
        }
        for agent in agents:
            spec_index = legacy_to_new.get(agent.name)
            if spec_index is None:
                continue
            marker = legacy_prompt_markers.get(agent.name, "")
            if marker and marker not in (agent.system_prompt or ""):
                continue
            spec = default_agent_specs[spec_index]
            desired_skill_ids = agent.skill_ids or resolve_skill_ids(spec["skill_names"])
            self.update_agent(
                agent.id,
                AgentDefinitionUpdate(
                    name=spec["name"],
                    description=spec["description"],
                    system_prompt=spec["system_prompt"],
                    model=agent.model,
                    skill_ids=desired_skill_ids,
                    builtin_capabilities=agent.builtin_capabilities,
                    mcp_server_ids=agent.mcp_server_ids,
                ),
            )
        agents = self.list_agents()

        if not agents:
            for spec in default_agent_specs:
                self.create_agent(
                    AgentDefinitionCreate(
                        name=spec["name"],
                        description=spec["description"],
                        system_prompt=spec["system_prompt"],
                        skill_ids=resolve_skill_ids(spec["skill_names"]),
                        builtin_capabilities=[],
                    )
                )
            agents = self.list_agents()

        spec_by_name = {spec["name"]: spec for spec in default_agent_specs}
        for agent in agents:
            spec = spec_by_name.get(agent.name)
            if not spec:
                continue
            desired = resolve_skill_ids(spec["skill_names"])
            if desired and not agent.skill_ids:
                self.set_agent_skill_ids(agent.id, desired)
        self._materialize_db_skills_to_files()
        self._skill_repo._migrate_and_clear_db_skills()


# Backward-compatible alias for existing imports.
InMemoryPlaygroundStore = SQLitePlaygroundStore


store = SQLitePlaygroundStore()
