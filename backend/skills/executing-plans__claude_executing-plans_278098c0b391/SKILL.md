---
name: executing-plans
description: Use when subagents are NOT available but you have an approved plan from writing-plans. Execute plan tasks in batches with human checkpoint reviews between batches. Prefer subagent-driven-development when subagents are available.
---

# Executing Plans

Batch execution of plan tasks with human checkpoints between batches.

## When to Use
- You have an approved plan from writing-plans
- Subagents are NOT available (if they are, use subagent-driven-development instead)
- You need human oversight between batches of work

## Process

### Step 1: Load & Review
- Read the plan file completely
- Critically review: are there any concerns, ambiguities, or gaps?
- If issues found, raise them before executing anything

### Step 2: Execute Tasks in Batches
For each batch:
1. **Announce the batch** — which tasks you're about to execute
2. **Mark tasks in_progress** — update the plan
3. **Follow steps exactly** — do not deviate from the plan
4. **Run verifications after each task** — confirm tests pass
5. **Commit after each task** — granular, bisectable history
6. **Mark tasks complete** — update plan status
7. **Pause at checkpoint** — present results, wait for human approval before next batch

### Step 3: Complete Development
- After ALL tasks are done, invoke `finishing-a-development-branch`

## Checkpoint Review Format
After each batch, present:
- What was completed
- Test results (all passing?)
- Any issues encountered
- Next batch preview
- WAIT for human approval before proceeding

## Stop Conditions
- **Blocker:** A technical issue that prevents progress
- **Ambiguous instruction:** The plan is unclear — ask for clarification
- **Repeated verification failures:** Something is wrong with the approach (3+ attempts)
- **Critical plan gap:** The plan missed something important — pause and replan

## Do NOT
- Execute tasks without pausing at checkpoints
- Skip verifications
- Deviate from the plan without asking
- Continue past a stop condition without resolution
