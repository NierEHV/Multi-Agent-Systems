from __future__ import annotations

from app.schemas import WorkflowDefinitionCreate, WorkflowDefinitionUpdate


def test_create_workflow(workflow_repo, seeded_agent):
    wf = workflow_repo.create_workflow(
        WorkflowDefinitionCreate(
            name="Test WF",
            type="router_specialists",
            specialist_agent_ids=[seeded_agent.id],
            router_prompt="Route me.",
            finalizer_enabled=False,
        )
    )
    assert wf.id.startswith("workflow_")
    assert wf.type == "router_specialists"
    assert len(wf.specialist_agent_ids) == 1


def test_list_workflows(workflow_repo, seeded_workflow):
    workflows = workflow_repo.list_workflows()
    assert len(workflows) >= 1
    ids = [w.id for w in workflows]
    assert seeded_workflow.id in ids


def test_get_workflow_found(workflow_repo, seeded_workflow):
    found = workflow_repo.get_workflow(seeded_workflow.id)
    assert found is not None
    assert found.id == seeded_workflow.id


def test_get_workflow_not_found(workflow_repo):
    assert workflow_repo.get_workflow("nonexistent") is None


def test_update_workflow(workflow_repo, seeded_workflow, seeded_agent):
    updated = workflow_repo.update_workflow(
        seeded_workflow.id,
        WorkflowDefinitionUpdate(
            name="Updated WF",
            type="planner_executor",
            specialist_agent_ids=[seeded_agent.id],
            router_prompt="New route.",
            finalizer_enabled=False,
        ),
    )
    assert updated is not None
    assert updated.name == "Updated WF"
    assert updated.type == "planner_executor"


def test_update_workflow_not_found(workflow_repo, seeded_agent):
    result = workflow_repo.update_workflow(
        "nonexistent",
        WorkflowDefinitionUpdate(
            name="X",
            type="router_specialists",
            specialist_agent_ids=[seeded_agent.id],
            router_prompt="X",
            finalizer_enabled=True,
        ),
    )
    assert result is None


def test_delete_workflow(workflow_repo, seeded_workflow):
    assert workflow_repo.delete_workflow(seeded_workflow.id) is True
    assert workflow_repo.get_workflow(seeded_workflow.id) is None


def test_delete_workflow_not_found(workflow_repo):
    assert workflow_repo.delete_workflow("nonexistent") is False
