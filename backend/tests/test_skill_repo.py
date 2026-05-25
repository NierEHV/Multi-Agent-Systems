from __future__ import annotations

from app.schemas import SkillDefinitionCreate


def test_create_skill(skill_repo):
    skill = skill_repo.create_skill(
        SkillDefinitionCreate(
            name="Test Skill",
            description="A test skill",
            instruction="Do something useful.",
        )
    )
    assert skill.id.startswith("skill_")
    assert skill.name == "Test Skill"
    assert skill.instruction == "Do something useful."


def test_list_skills(skill_repo):
    skill = skill_repo.create_skill(
        SkillDefinitionCreate(
            name="List Test",
            description="Desc",
            instruction="Instructions here.",
        )
    )
    skills = skill_repo.list_skills()
    assert len(skills) >= 1
    ids = [s.id for s in skills]
    assert skill.id in ids


def test_get_skill_found(skill_repo):
    skill = skill_repo.create_skill(
        SkillDefinitionCreate(
            name="Test", description="Desc", instruction="Do it."
        )
    )
    found = skill_repo.get_skill(skill.id)
    assert found is not None
    assert found.id == skill.id


def test_get_skill_not_found(skill_repo):
    assert skill_repo.get_skill("nonexistent") is None


def test_delete_skill(skill_repo):
    skill = skill_repo.create_skill(
        SkillDefinitionCreate(
            name="To Delete", description="Desc", instruction="Do it."
        )
    )
    assert skill_repo.delete_skill(skill.id) is True
    assert skill_repo.get_skill(skill.id) is None


def test_delete_skill_not_found(skill_repo):
    assert skill_repo.delete_skill("nonexistent") is False
