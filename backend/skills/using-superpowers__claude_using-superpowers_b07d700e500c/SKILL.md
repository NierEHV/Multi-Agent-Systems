---
name: using-superpowers
description: Use at the start of every coding session. Meta-skill that orchestrates the complete superpowers workflow. Invoke this first, and it will guide you through brainstorming → writing-plans → implementation → review → completion.
---

# Using Superpowers

Meta-skill: the conductor for the entire superpowers workflow.

## When to Use
- At the start of ANY coding session
- When asked to build, create, add, modify, fix, implement, or design anything
- Before any code is written
- Use this FIRST — it will invoke other skills in the correct order

## The Complete Workflow

```
using-superpowers (YOU ARE HERE)
  │
  ├── 1. brainstorming
  │     Design-first. Present design. Get approval.
  │     HARD-GATE: No code before approved design.
  │
  ├── 2. using-git-worktrees
  │     Create isolated workspace on a new branch.
  │
  ├── 3. writing-plans
  │     Break design into 2-5 minute TDD tasks.
  │     HARD-GATE: No implementation before approved plan.
  │
  ├── 4. Implementation (choose one):
  │     ├── subagent-driven-development (preferred)
  │     │     Fresh subagent per task + two-stage review
  │     └── executing-plans
  │           Batch execution with human checkpoints
  │
  ├── 5. requesting-code-review
  │     Adversarial review against the plan.
  │
  ├── 6. receiving-code-review
  │     Address all findings. Verify fixes.
  │
  └── 7. finishing-a-development-branch
        Final verification. Merge/PR/keep/discard. Clean up.
```

## Key Principles

### Design Before Code
Never write code before an approved design. Even "simple" things. Even "obvious" fixes. The brainstorming skill enforces this with a HARD-GATE.

### Test Before Implementation
Every production code change starts with a failing test. TDD is not optional — it's the methodology.

### Review Before Merge
No code goes to main without adversarial review against the plan.

### Verify Before Complete
Never claim something works without checking. Tests pass, feature works, no regressions.

## Gate System

| Gate | Skill | What It Blocks |
|------|-------|---------------|
| Design Gate | brainstorming | Any implementation |
| Plan Gate | writing-plans | Any implementation |
| Test Gates | test-driven-development | Production code without tests |
| Review Gate | requesting-code-review | Merging without review |
| Completion Gate | verification-before-completion | Claiming "done" without proof |

## Quick Reference

| I want to... | Skill to use |
|-------------|-------------|
| Start something new | brainstorming |
| Plan implementation | writing-plans |
| Write code | test-driven-development |
| Execute a plan | subagent-driven-development |
| Review code | requesting-code-review |
| Process feedback | receiving-code-review |
| Debug something | systematic-debugging |
| Check my work | verification-before-completion |
| Finish and merge | finishing-a-development-branch |
| Create a skill | writing-skills |
| Speed up research | dispatching-parallel-agents |
| Isolate work | using-git-worktrees |

## Anti-Patterns
- "I'll just quickly fix this without going through the workflow"
- Skipping brainstorming because "the fix is obvious"
- Writing implementation before tests
- Merging without review
- Claiming "done" without verification
