from __future__ import annotations

import json
import queue
import threading
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from .dependencies import get_llm_gateway, get_store
from .schemas import (
    AgentDefinition,
    AgentDefinitionCreate,
    AgentDefinitionUpdate,
    AppSettings,
    Conversation,
    ConversationCreate,
    ConversationDetail,
    MCPServerCreate,
    MCPServerDefinition,
    MCPServerUpdate,
    SkillDefinition,
    SkillDefinitionCreate,
    SkillInstallResponse,
    SkillSyncRequest,
    SkillSyncResponse,
    TraceEvent,
    WorkflowDefinition,
    WorkflowDefinitionCreate,
    WorkflowDefinitionUpdate,
    WorkflowGraph,
    WorkflowRunRequest,
    WorkflowRunResponse,
)
from .settings_bridge import (
    apply_structured_settings,
    normalize_structured_settings,
    settings,
)
from .skillhub_client import skillhub_client
from .store import SQLitePlaygroundStore
from .workflows.planner_executor.workflow import build_planner_graph, run_planner_executor
from .workflows.peer_handoff.workflow import build_peer_handoff_graph, run_peer_handoff
from .workflows.router_specialists.workflow import build_router_graph, run_router_specialists
from .workflows.single_agent_chat.workflow import build_single_agent_graph, run_single_agent_chat
from .workflows.supervisor_dynamic.workflow import build_supervisor_graph, run_supervisor_dynamic


router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/settings", response_model=AppSettings)
def get_app_settings(store: SQLitePlaygroundStore = Depends(get_store)) -> AppSettings:
    structured = normalize_structured_settings(store.get_app_settings_payload())
    return AppSettings(
        model_profiles=structured["model_profiles"],  # type: ignore[arg-type]
        active_model_profile_id=str(structured["active_model_profile_id"] or "") or None,
        env_vars=structured["env_vars"],  # type: ignore[arg-type]
        env_path=settings.APP_ENV_PATH,
    )


@router.put("/settings", response_model=AppSettings)
def update_app_settings(
    payload: AppSettings,
    store: SQLitePlaygroundStore = Depends(get_store),
    llm_gateway=Depends(get_llm_gateway),
) -> AppSettings:
    previous = store.get_app_settings_payload()
    current = normalize_structured_settings(payload.model_dump())
    store.save_app_settings_payload(current)
    apply_structured_settings(previous, current)
    llm_gateway.refresh_client()
    structured = normalize_structured_settings(store.get_app_settings_payload())
    return AppSettings(
        model_profiles=structured["model_profiles"],  # type: ignore[arg-type]
        active_model_profile_id=str(structured["active_model_profile_id"] or "") or None,
        env_vars=structured["env_vars"],  # type: ignore[arg-type]
        env_path=settings.APP_ENV_PATH,
    )


@router.get("/workflow-templates")
def list_workflow_templates(store: SQLitePlaygroundStore = Depends(get_store)):
    return store.get_templates()


@router.get("/skills", response_model=list[SkillDefinition])
def list_skills(
    store: SQLitePlaygroundStore = Depends(get_store),
    llm_gateway=Depends(get_llm_gateway),
) -> list[SkillDefinition]:
    skills = store.list_skills()
    for skill in skills:
        skill.runtime_preflight = llm_gateway.build_skill_preflight(skill)
    return skills


@router.post("/skills", response_model=SkillDefinition)
def create_skill(
    payload: SkillDefinitionCreate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> SkillDefinition:
    return store.create_skill(payload)


@router.post("/skills/{skill_id}/install", response_model=SkillInstallResponse)
def install_skill(
    skill_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> SkillInstallResponse:
    skill = store.get_skill(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="Skill not found.")

    provider = str(skill.source_provider or "").strip().lower()
    source_skill_id = str(skill.source_skill_id or "").strip() or None

    if provider == "skillhub":
        if not source_skill_id:
            raise HTTPException(status_code=400, detail="SkillHub skill missing source_skill_id.")
        try:
            remote = skillhub_client.fetch_skill_package(source_skill_id)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except RuntimeError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error

        package_files = remote.package_files or {}
        if not package_files:
            raise HTTPException(
                status_code=409,
                detail=(
                    "SkillHub returned metadata only (no package files). "
                    "This skill cannot be truly installed yet."
                ),
            )

        installed = store.install_skill_package(
            skill_id=skill.id,
            name=remote.name or skill.name,
            description=remote.description or skill.description,
            instruction=remote.instruction or skill.instruction,
            tool=remote.tool,
            package_files=package_files,
        )
        if installed is None:
            raise HTTPException(status_code=404, detail="Skill not found.")

        return SkillInstallResponse(
            skill_id=installed.id,
            skill_name=installed.name,
            source_provider=installed.source_provider,
            source_skill_id=installed.source_skill_id,
            downloaded_files=len(package_files),
            tool_enabled=bool(installed.tool),
            message=f"Skill package downloaded: {len(package_files)} files.",
        )

    # Local/manual skill: package already exists in local store.
    return SkillInstallResponse(
        skill_id=skill.id,
        skill_name=skill.name,
        source_provider=skill.source_provider,
        source_skill_id=skill.source_skill_id,
        downloaded_files=0,
        tool_enabled=bool(skill.tool),
        message="Local skill is ready.",
    )


@router.post("/skills/sync", response_model=SkillSyncResponse)
def sync_skills(
    payload: SkillSyncRequest,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> SkillSyncResponse:
    if payload.provider != "skillhub":
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {payload.provider}")

    query = (payload.query or "").strip() or "search"

    try:
        remote_skills = skillhub_client.fetch_skills(query=query, limit=payload.limit)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    imported, updated = store.upsert_marketplace_skills(
        source_provider="skillhub",
        skills=[
            {
                "source_skill_id": skill.source_skill_id,
                "name": skill.name,
                "description": skill.description,
                "instruction": skill.instruction,
                "tool": skill.tool,
                "package_files": skill.package_files,
            }
            for skill in remote_skills
        ],
    )

    return SkillSyncResponse(
        provider="skillhub",
        query=query,
        fetched=len(remote_skills),
        imported=imported,
        updated=updated,
    )


@router.delete("/skills/{skill_id}")
def delete_skill(
    skill_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> dict[str, bool]:
    skill = store.get_skill(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="Skill not found.")

    agents = store.list_agents()
    used_by = [agent for agent in agents if skill_id in (agent.skill_ids or [])]
    if used_by:
        names = ", ".join(agent.name for agent in used_by[:5])
        raise HTTPException(
            status_code=409,
            detail=f"Skill is still used by agent(s): {names}",
        )

    deleted = store.delete_skill(skill_id)
    return {"deleted": deleted}


def _validate_skill_ids(store: SQLitePlaygroundStore, skill_ids: list[str]) -> None:
    missing_ids = [skill_id for skill_id in skill_ids if store.get_skill(skill_id) is None]
    if missing_ids:
        raise HTTPException(status_code=400, detail=f"These skill IDs do not exist: {missing_ids}")


def _validate_mcp_server_ids(store: SQLitePlaygroundStore, mcp_server_ids: list[str]) -> None:
    missing_ids = [sid for sid in mcp_server_ids if store.get_mcp_server(sid) is None]
    if missing_ids:
        raise HTTPException(status_code=400, detail=f"These MCP server IDs do not exist: {missing_ids}")


@router.get("/agents", response_model=list[AgentDefinition])
def list_agents(store: SQLitePlaygroundStore = Depends(get_store)) -> list[AgentDefinition]:
    return store.list_agents()


@router.post("/agents", response_model=AgentDefinition)
def create_agent(
    payload: AgentDefinitionCreate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> AgentDefinition:
    _validate_skill_ids(store, payload.skill_ids)
    _validate_mcp_server_ids(store, payload.mcp_server_ids)
    return store.create_agent(payload)


@router.put("/agents/{agent_id}", response_model=AgentDefinition)
def update_agent(
    agent_id: str,
    payload: AgentDefinitionUpdate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> AgentDefinition:
    _validate_skill_ids(store, payload.skill_ids)
    _validate_mcp_server_ids(store, payload.mcp_server_ids)
    updated = store.update_agent(agent_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Agent not found.")
    return updated


@router.delete("/agents/{agent_id}")
def delete_agent(
    agent_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> dict[str, bool]:
    agent = store.get_agent(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found.")

    usage = store.agent_usage_workflows(agent_id)
    if usage:
        names = ", ".join(workflow.name for workflow in usage[:5])
        raise HTTPException(
            status_code=409,
            detail=f"Agent is still used by workflow(s): {names}",
        )

    deleted = store.delete_agent(agent_id)
    return {"deleted": deleted}


@router.get("/workflows", response_model=list[WorkflowDefinition])
def list_workflows(store: SQLitePlaygroundStore = Depends(get_store)) -> list[WorkflowDefinition]:
    return store.list_workflows()


def _required_agent_count(store: SQLitePlaygroundStore, workflow_type: str) -> int:
    for template in store.get_templates():
        if template.type == workflow_type:
            return template.required_agent_count
    return 2


@router.post("/workflows", response_model=WorkflowDefinition)
def create_workflow(
    payload: WorkflowDefinitionCreate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> WorkflowDefinition:
    missing_ids = [agent_id for agent_id in payload.specialist_agent_ids if store.get_agent(agent_id) is None]
    if missing_ids:
        raise HTTPException(status_code=400, detail=f"These agent IDs do not exist: {missing_ids}")

    required_count = _required_agent_count(store, payload.type)
    if len(payload.specialist_agent_ids) < required_count:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{payload.type} requires at least {required_count} agents, "
                f"but got {len(payload.specialist_agent_ids)}."
            ),
        )
    return store.create_workflow(payload)


@router.put("/workflows/{workflow_id}", response_model=WorkflowDefinition)
def update_workflow(
    workflow_id: str,
    payload: WorkflowDefinitionUpdate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> WorkflowDefinition:
    missing_ids = [agent_id for agent_id in payload.specialist_agent_ids if store.get_agent(agent_id) is None]
    if missing_ids:
        raise HTTPException(status_code=400, detail=f"These agent IDs do not exist: {missing_ids}")

    required_count = _required_agent_count(store, payload.type)
    if len(payload.specialist_agent_ids) < required_count:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{payload.type} requires at least {required_count} agents, "
                f"but got {len(payload.specialist_agent_ids)}."
            ),
        )

    updated = store.update_workflow(workflow_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return updated


@router.delete("/workflows/{workflow_id}")
def delete_workflow(
    workflow_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> dict[str, bool]:
    workflow = store.get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    deleted = store.delete_workflow(workflow_id)
    return {"deleted": deleted}


# ============ MCP Server API ============


@router.get("/mcp-servers", response_model=list[MCPServerDefinition])
def list_mcp_servers(store: SQLitePlaygroundStore = Depends(get_store)) -> list[MCPServerDefinition]:
    return store.list_mcp_servers()


@router.post("/mcp-servers", response_model=MCPServerDefinition)
def create_mcp_server(
    payload: MCPServerCreate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> MCPServerDefinition:
    return store.create_mcp_server(payload)


@router.put("/mcp-servers/{server_id}", response_model=MCPServerDefinition)
def update_mcp_server(
    server_id: str,
    payload: MCPServerUpdate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> MCPServerDefinition:
    updated = store.update_mcp_server(server_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="MCP server not found.")
    return updated


@router.delete("/mcp-servers/{server_id}")
def delete_mcp_server(
    server_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> dict[str, bool]:
    server = store.get_mcp_server(server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server not found.")

    agents = store.list_agents()
    used_by = [agent for agent in agents if server_id in (agent.mcp_server_ids or [])]
    if used_by:
        names = ", ".join(agent.name for agent in used_by[:5])
        raise HTTPException(
            status_code=409,
            detail=f"MCP server is still used by agent(s): {names}",
        )

    deleted = store.delete_mcp_server(server_id)
    return {"deleted": deleted}


def _resolve_agents(store: SQLitePlaygroundStore, workflow: WorkflowDefinition) -> list[AgentDefinition]:
    agents = [store.get_agent(agent_id) for agent_id in workflow.specialist_agent_ids]
    return [agent for agent in agents if agent is not None]


@router.get("/workflows/{workflow_id}/graph", response_model=WorkflowGraph)
def get_workflow_graph(
    workflow_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> WorkflowGraph:
    workflow = store.get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")

    agents = _resolve_agents(store, workflow)
    if workflow.type == "router_specialists":
        return build_router_graph(workflow, agents)
    if workflow.type == "planner_executor":
        return build_planner_graph(workflow, agents)
    if workflow.type == "supervisor_dynamic":
        return build_supervisor_graph(workflow, agents)
    if workflow.type == "single_agent_chat":
        return build_single_agent_graph(workflow, agents)
    if workflow.type == "peer_handoff":
        return build_peer_handoff_graph(workflow, agents)

    raise HTTPException(status_code=400, detail=f"Unsupported workflow type: {workflow.type}")


def _dispatch_run(
    store: SQLitePlaygroundStore,
    workflow: WorkflowDefinition,
    user_input: str,
    conversation_id: str | None = None,
    on_event: Callable[[TraceEvent], None] | None = None,
) -> WorkflowRunResponse:
    history = []
    if conversation_id:
        recent = store.get_recent_messages(conversation_id, limit=2)
        history = [{"role": msg.role, "content": msg.content} for msg in recent]

    if workflow.type == "router_specialists":
        return run_router_specialists(store, workflow, user_input, history=history, on_event=on_event)
    if workflow.type == "planner_executor":
        return run_planner_executor(store, workflow, user_input, history=history, on_event=on_event)
    if workflow.type == "supervisor_dynamic":
        return run_supervisor_dynamic(store, workflow, user_input, history=history, on_event=on_event)
    if workflow.type == "single_agent_chat":
        return run_single_agent_chat(store, workflow, user_input, history=history, on_event=on_event)
    if workflow.type == "peer_handoff":
        return run_peer_handoff(store, workflow, user_input, history=history, on_event=on_event)
    raise HTTPException(status_code=400, detail=f"Unsupported workflow type: {workflow.type}")


@router.post("/runs", response_model=WorkflowRunResponse)
def run_workflow(
    payload: WorkflowRunRequest,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> WorkflowRunResponse:
    workflow = store.get_workflow(payload.workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")

    conversation_id = payload.conversation_id
    if not conversation_id:
        conversation = store.create_conversation(
            ConversationCreate(workflow_id=payload.workflow_id)
        )
        conversation_id = conversation.id

    result = _dispatch_run(store, workflow, payload.user_input, conversation_id=conversation_id)

    store.create_message(
        conversation_id=conversation_id,
        role="user",
        content=payload.user_input,
    )
    store.create_message(
        conversation_id=conversation_id,
        role="assistant",
        content=result.assistant_message,
        agent_name=result.artifacts.route_agent_name,
    )

    if store.get_conversation(conversation_id).title is None:
        title = payload.user_input[:50] + ("..." if len(payload.user_input) > 50 else "")
        store.update_conversation_title(conversation_id, title)

    result.conversation_id = conversation_id
    return result


@router.post("/runs/stream")
def run_workflow_stream(
    payload: WorkflowRunRequest,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> StreamingResponse:
    workflow = store.get_workflow(payload.workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")

    conversation_id = payload.conversation_id
    if not conversation_id:
        conversation = store.create_conversation(
            ConversationCreate(workflow_id=payload.workflow_id)
        )
        conversation_id = conversation.id

    stream_queue: queue.Queue[tuple[str, dict | None]] = queue.Queue()

    def on_trace(event: TraceEvent) -> None:
        stream_queue.put(("trace", event.model_dump()))

    def worker() -> None:
        try:
            result = _dispatch_run(store, workflow, payload.user_input, conversation_id=conversation_id, on_event=on_trace)

            store.create_message(
                conversation_id=conversation_id,
                role="user",
                content=payload.user_input,
            )
            store.create_message(
                conversation_id=conversation_id,
                role="assistant",
                content=result.assistant_message,
                agent_name=result.artifacts.route_agent_name,
            )

            if store.get_conversation(conversation_id).title is None:
                title = payload.user_input[:50] + ("..." if len(payload.user_input) > 50 else "")
                store.update_conversation_title(conversation_id, title)

            result.conversation_id = conversation_id
            stream_queue.put(("final", result.model_dump()))
        except Exception as error:  # noqa: BLE001
            stream_queue.put(("error", {"message": str(error)}))
        finally:
            stream_queue.put(("end", None))

    threading.Thread(target=worker, daemon=True).start()

    def event_stream():
        while True:
            event_name, body = stream_queue.get()
            if event_name == "end":
                yield "event: end\ndata: {}\n\n"
                break
            yield f"event: {event_name}\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ============ Conversation API ============

@router.get("/conversations", response_model=list[Conversation])
def list_conversations(
    workflow_id: str | None = None,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> list[Conversation]:
    return store.list_conversations(workflow_id=workflow_id)


@router.post("/conversations", response_model=Conversation)
def create_conversation(
    payload: ConversationCreate,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> Conversation:
    workflow = store.get_workflow(payload.workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return store.create_conversation(payload)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> ConversationDetail:
    conversation = store.get_conversation_with_messages(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    store: SQLitePlaygroundStore = Depends(get_store),
) -> dict[str, bool]:
    deleted = store.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True}
