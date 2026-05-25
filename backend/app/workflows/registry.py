from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from ..schemas import WorkflowDefinition, WorkflowGraph, WorkflowRunResponse
from ..store import InMemoryPlaygroundStore


WorkflowGraphBuilder = Callable[[WorkflowDefinition, List[Any]], WorkflowGraph]
WorkflowRunner = Callable[
    [InMemoryPlaygroundStore, WorkflowDefinition, str, Optional[List[Dict[str, str]]], Optional[Callable[..., None]]],
    WorkflowRunResponse,
]


class WorkflowRegistry:
    _graph_builders: dict[str, WorkflowGraphBuilder] = {}
    _runners: dict[str, WorkflowRunner] = {}

    @classmethod
    def register(
        cls,
        workflow_type: str,
        *,
        graph_builder: WorkflowGraphBuilder,
        runner: WorkflowRunner,
    ) -> None:
        cls._graph_builders[workflow_type] = graph_builder
        cls._runners[workflow_type] = runner

    @classmethod
    def build_graph(
        cls,
        workflow_type: str,
        workflow: WorkflowDefinition,
        agents: list[Any],
    ) -> WorkflowGraph:
        builder = cls._graph_builders.get(workflow_type)
        if builder is None:
            raise ValueError(f"Unsupported workflow type: {workflow_type}")
        return builder(workflow, agents)

    @classmethod
    def run(
        cls,
        workflow_type: str,
        store: InMemoryPlaygroundStore,
        workflow: WorkflowDefinition,
        user_input: str,
        history: list[dict[str, str]] | None = None,
        on_event: Callable | None = None,
    ) -> WorkflowRunResponse:
        runner = cls._runners.get(workflow_type)
        if runner is None:
            raise ValueError(f"Unsupported workflow type: {workflow_type}")
        return runner(store, workflow, user_input, history, on_event)

    @classmethod
    def get_types(cls) -> list[str]:
        return list(cls._graph_builders.keys())


# ---------------------------------------------------------------------------
# Auto-register all workflows on import
# ---------------------------------------------------------------------------

def _register_all() -> None:
    from .router_specialists.workflow import build_router_graph, run_router_specialists
    from .planner_executor.workflow import build_planner_graph, run_planner_executor
    from .supervisor_dynamic.workflow import build_supervisor_graph, run_supervisor_dynamic
    from .single_agent_chat.workflow import build_single_agent_graph, run_single_agent_chat
    from .peer_handoff.workflow import build_peer_handoff_graph, run_peer_handoff

    WorkflowRegistry.register("router_specialists", graph_builder=build_router_graph, runner=run_router_specialists)
    WorkflowRegistry.register("planner_executor", graph_builder=build_planner_graph, runner=run_planner_executor)
    WorkflowRegistry.register("supervisor_dynamic", graph_builder=build_supervisor_graph, runner=run_supervisor_dynamic)
    WorkflowRegistry.register("single_agent_chat", graph_builder=build_single_agent_graph, runner=run_single_agent_chat)
    WorkflowRegistry.register("peer_handoff", graph_builder=build_peer_handoff_graph, runner=run_peer_handoff)


_register_all()
