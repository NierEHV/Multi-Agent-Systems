---
name: writing-skills
description: Use when creating a new skill or editing an existing one. Writing skills IS Test-Driven Development applied to process documentation. No skill without a failing test first.
---

# Writing Skills

TDD applied to process documentation. Create skills that actually fix agent failures.

## The Iron Law
**NO SKILL WITHOUT A FAILING TEST FIRST.**

This applies to NEW skills AND edits. No exceptions — not for "simple additions," "just adding a section," or "documentation updates."

## TDD for Skills

| TDD Phase | Skill Creation |
|-----------|---------------|
| Test case | Pressure scenario with agent |
| Production code | SKILL.md document |
| RED (test fails) | Agent violates rule without skill (baseline) |
| GREEN (test passes) | Agent complies with skill present |
| Refactor | Close loopholes while maintaining compliance |

## Process

### 1. Write Test First
Before writing any skill content:
1. Identify the specific behavior you want to change
2. Create a scenario where an agent would do the WRONG thing
3. Run the scenario WITHOUT the skill — document the failure
4. Capture the EXACT rationalizations the agent uses to justify wrong behavior

### 2. Watch It Fail
Document concretely:
- What did the agent do wrong?
- What rationalizations did it use?
- What should it have done instead?
- Why wasn't existing guidance sufficient?

### 3. Write Minimal Skill
Address ONLY the specific failures you observed:
- Use the agent's own rationalizations to preempt them
- Add HARD-GATE blocks for non-negotiable rules
- Include anti-patterns the agent actually exhibited
- Be specific, not generic

### 4. Watch It Pass
Run the SAME scenario with the skill present:
- Did the agent comply?
- If not, what NEW rationalizations appeared?
- Close those loopholes and re-test

### 5. Refactor Cycle
- Find new rationalizations → plug → re-verify
- Remove redundant guidance
- Keep the skill as SHORT as possible while maintaining compliance
- ~200 words for frequently-loaded skills

## Skill Structure
```markdown
---
name: skill-name
description: Describe WHEN to use, not WHAT the skill does. Start with "Use when..."
---

# Skill Title

Brief overview (1-2 sentences).

## When to Use
Specific triggers and conditions.

## The Iron Law (if applicable)
Non-negotiable rule with NO exceptions.

## Process
Step-by-step instructions.

## Anti-Patterns
Specific things the agent actually did wrong — not theoretical.

## Red Flags
When to stop and reconsider.
```

## Anti-Patterns When Writing Skills
- Writing a skill because "this seems useful" without a failing test
- Generic advice that sounds good but doesn't fix specific failures
- Overly long skills (agents skim long documents)
- Describing WHAT instead of WHEN to use in the description
- Adding instructions without a verified failure case
