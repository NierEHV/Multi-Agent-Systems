from __future__ import annotations

from app.domain.base import _new_id


def test_new_id_generates_prefixed_id():
    result = _new_id("agent")
    assert result.startswith("agent_")
    assert len(result) > len("agent_")


def test_new_id_is_unique():
    ids = {_new_id("test") for _ in range(100)}
    assert len(ids) == 100


def test_new_id_prefix_variations():
    assert _new_id("workflow").startswith("workflow_")
    assert _new_id("skill").startswith("skill_")
    assert _new_id("conv").startswith("conv_")
