---
name: subagent-driven-development
description: Use after writing-plans produces an approved plan and subagents are available. Dispatches fresh subagents per task with two-stage review. Prefer this over executing-plans when possible.
---

# Subagent-Driven Development

Dispatch a fresh subagent for each task with mandatory two-stage review.

## When to Use
- You have an approved plan from writing-plans
- Subagents (Agent tool) are available
- You want continuous execution with quality gates

## Per-Task Loop

For each task in the plan:

### 1. Dispatch Implementer Subagent
- Fresh subagent with the task description and exact file paths
- Subagent writes code following TDD
- Subagent commits when each sub-step is green

### 2. Spec Compliance Review (Stage 1)
- Fresh subagent reviews the implementation against the plan
- Checks: does the code do what the plan says?
- Reports: spec violations, missing requirements, scope deviations
- Status codes:
  - `DONE` — All spec requirements met
  - `DONE_WITH_CONCERNS` — Spec met but with noted issues (list them)
  - `NEEDS_CONTEXT` — Blocked on a decision or clarification
  - `BLOCKED` — Cannot proceed (technical blocker)

### 3. Code Quality Review (Stage 2)
- Fresh subagent reviews code quality
- Checks: correctness, security, maintainability, performance
- No review of spec compliance (that's stage 1's job)
- Reports: severity-graded issues with specific fix recommendations

### 4. Mark Task Complete
- Only after BOTH reviews pass
- Update the plan with status

## Model Selection Strategy
- **Cheap/fast models**: mechanical tasks, simple tests, formatting
- **Capable models**: code review, architecture decisions, complex logic
- Match model to task complexity — don't use expensive models for simple work

## Critical Rules

### Never Skip Reviews
Both stage 1 and stage 2 reviews are MANDATORY for every task. No exceptions for "simple" or "trivial" changes.

### Never Start on Main/Master
Always work in an isolated branch or worktree. Use `using-git-worktrees` skill.

### Never Dispatch Parallel Implementation Subagents
Tasks are sequential by design. Each task builds on the previous. Parallel execution causes merge conflicts and integration failures.

## Status Protocol

| Status | Meaning | Action |
|--------|---------|--------|
| `DONE` | Perfect, no issues | Proceed to next task |
| `DONE_WITH_CONCERNS` | Workable but issues noted | Review concerns, decide whether to address now or file follow-up |
| `NEEDS_CONTEXT` | Needs human input | Present the question clearly, wait for answer |
| `BLOCKED` | Cannot proceed | Explain the blocker, suggest alternatives |

## Stop Conditions
- Blocker that cannot be resolved
- Ambiguous instruction that needs human clarification
- Repeated verification failures (3+ attempts)
- Critical gap discovered in the plan

## Completion
After ALL tasks complete, invoke `finishing-a-development-branch`.
