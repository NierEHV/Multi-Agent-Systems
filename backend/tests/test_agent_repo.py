from __future__ import annotations

from app.schemas import AgentDefinitionCreate, AgentDefinitionUpdate


def test_create_agent(agent_repo):
    agent = agent_repo.create_agent(
        AgentDefinitionCreate(
            name="Test",
            description="Desc",
            system_prompt="Be helpful.",
            model="gpt-4o-mini",
            model_profile_id=None,
            skill_ids=[],
            builtin_capabilities=[],
            mcp_server_ids=[],
        )
    )
    assert agent.id.startswith("agent_")
    assert agent.name == "Test"
    assert agent.description == "Desc"


def test_list_agents(agent_repo, seeded_agent):
    agents = agent_repo.list_agents()
    assert len(agents) >= 1
    ids = [a.id for a in agents]
    assert seeded_agent.id in ids


def test_get_agent_found(agent_repo, seeded_agent):
    found = agent_repo.get_agent(seeded_agent.id)
    assert found is not None
    assert found.id == seeded_agent.id
    assert found.name == seeded_agent.name


def test_get_agent_not_found(agent_repo):
    assert agent_repo.get_agent("nonexistent") is None


def test_update_agent(agent_repo, seeded_agent):
    updated = agent_repo.update_agent(
        seeded_agent.id,
        AgentDefinitionUpdate(
            name="Updated Agent",
            description="Updated desc",
            system_prompt="Updated prompt",
            model="gpt-4o",
            model_profile_id=None,
            skill_ids=[],
            builtin_capabilities=["filesystem"],
            mcp_server_ids=[],
        ),
    )
    assert updated is not None
    assert updated.name == "Updated Agent"
    assert updated.description == "Updated desc"
    assert "filesystem" in updated.builtin_capabilities


def test_update_agent_not_found(agent_repo):
    result = agent_repo.update_agent(
        "nonexistent",
        AgentDefinitionUpdate(
            name="X",
            description="X",
            system_prompt="X",
            model=None,
            model_profile_id=None,
            skill_ids=[],
            builtin_capabilities=[],
            mcp_server_ids=[],
        ),
    )
    assert result is None


def test_delete_agent(agent_repo, seeded_agent):
    assert agent_repo.delete_agent(seeded_agent.id) is True
    assert agent_repo.get_agent(seeded_agent.id) is None


def test_delete_agent_not_found(agent_repo):
    assert agent_repo.delete_agent("nonexistent") is False


def test_agent_skill_ids_roundtrip(agent_repo, seeded_agent):
    agent_repo.set_agent_skill_ids(seeded_agent.id, ["skill_a", "skill_b"])
    updated = agent_repo.get_agent(seeded_agent.id)
    assert updated is not None
    assert updated.skill_ids == ["skill_a", "skill_b"]


def test_agent_mcp_server_ids_roundtrip(agent_repo, seeded_agent):
    agent_repo.set_agent_mcp_server_ids(seeded_agent.id, ["mcp_1"])
    updated = agent_repo.get_agent(seeded_agent.id)
    assert updated is not None
    assert updated.mcp_server_ids == ["mcp_1"]


def test_agent_usage_workflows(agent_repo, seeded_agent, seeded_workflow):
    usage = agent_repo.agent_usage_workflows(seeded_agent.id)
    assert len(usage) >= 1
    ids = [w.id for w in usage]
    assert seeded_workflow.id in ids


def test_agent_usage_workflows_no_match(agent_repo):
    usage = agent_repo.agent_usage_workflows("nonexistent")
    assert usage == []
