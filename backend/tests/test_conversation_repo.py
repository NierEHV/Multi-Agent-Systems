from __future__ import annotations

from app.schemas import ConversationCreate


def test_create_conversation(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    assert conv.id.startswith("conv_")
    assert conv.workflow_id == seeded_workflow.id
    assert conv.title is None


def test_list_conversations(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    all_conv = conversation_repo.list_conversations()
    ids = [c.id for c in all_conv]
    assert conv.id in ids


def test_list_conversations_filter_by_workflow(conversation_repo, seeded_workflow, workflow_repo, seeded_agent):
    wf2 = workflow_repo.create_workflow(
        __import__("app.schemas", fromlist=["WorkflowDefinitionCreate"]).WorkflowDefinitionCreate(
            name="WF2",
            type="single_agent_chat",
            specialist_agent_ids=[seeded_agent.id],
            router_prompt="Direct.",
            finalizer_enabled=False,
        )
    )
    c1 = conversation_repo.create_conversation(ConversationCreate(workflow_id=seeded_workflow.id))
    c2 = conversation_repo.create_conversation(ConversationCreate(workflow_id=wf2.id))

    filtered = conversation_repo.list_conversations(workflow_id=seeded_workflow.id)
    ids = [c.id for c in filtered]
    assert c1.id in ids
    assert c2.id not in ids


def test_get_conversation_found(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    found = conversation_repo.get_conversation(conv.id)
    assert found is not None
    assert found.id == conv.id


def test_get_conversation_not_found(conversation_repo):
    assert conversation_repo.get_conversation("nonexistent") is None


def test_create_message(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    msg = conversation_repo.create_message(
        conversation_id=conv.id, role="user", content="Hello!"
    )
    assert msg.id.startswith("msg_")
    assert msg.role == "user"
    assert msg.content == "Hello!"


def test_get_recent_messages(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    conversation_repo.create_message(conv.id, role="user", content="Q1")
    conversation_repo.create_message(conv.id, role="assistant", content="A1")
    recent = conversation_repo.get_recent_messages(conv.id, limit=2)
    assert len(recent) == 2


def test_update_conversation_title(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    conversation_repo.update_conversation_title(conv.id, "New Title")
    updated = conversation_repo.get_conversation(conv.id)
    assert updated.title == "New Title"


def test_delete_conversation(conversation_repo, seeded_workflow):
    conv = conversation_repo.create_conversation(
        ConversationCreate(workflow_id=seeded_workflow.id)
    )
    assert conversation_repo.delete_conversation(conv.id) is True
    assert conversation_repo.get_conversation(conv.id) is None


def test_delete_conversation_not_found(conversation_repo):
    assert conversation_repo.delete_conversation("nonexistent") is False
