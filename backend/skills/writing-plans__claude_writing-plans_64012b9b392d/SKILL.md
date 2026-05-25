---
name: writing-plans
description: Use after brainstorming is complete and the design is approved. Break work into 2-5 minute TDD tasks with exact file paths. Do NOT use for planning without an approved design.
---

# Writing Plans

Break approved designs into executable, bite-sized implementation plans.

## When to Use
- You have an approved design document from brainstorming
- You need to decompose work into implementable steps
- You are transitioning from design to execution

## Plan Structure

Every plan document MUST have:

### File Structure Map
Before defining tasks, list ALL files to be created or modified:
```
NEW: src/components/UserProfile.tsx
MODIFY: src/api/users.ts
NEW: tests/components/UserProfile.test.tsx
```

### Standard Header
- **Goal:** One sentence describing what this plan achieves
- **Architecture:** Key design decisions and patterns
- **Tech Stack:** Languages, frameworks, libraries used

### Step-by-Step Tasks (2-5 minutes each)
Each task follows TDD:
1. Write failing test
2. Run and confirm failure (not error, but expected failure)
3. Write minimal implementation
4. Run and confirm all tests pass
5. Commit

## Iron Rules

### NO Placeholders
Never write:
- "TBD"
- "TODO"
- "Add appropriate error handling"
- "Implement as needed"
- "etc."

Every step MUST contain actual, specific code or instructions.

### Self-Check Before Submission
- [ ] Every design requirement has a corresponding task
- [ ] No TBD, TODO, or similar placeholders
- [ ] All types are consistent across file boundaries
- [ ] Each task is independently executable
- [ ] Tasks are ordered by dependency
- [ ] File paths are exact and correct

## Example Plan Format

```
# Plan: Add User Profile Page

## File Structure
- NEW: src/pages/profile.tsx
- NEW: src/components/ProfileForm.tsx
- MODIFY: src/api/users.ts
- NEW: tests/pages/profile.test.tsx
- NEW: tests/components/ProfileForm.test.tsx

## Tasks

### Task 1: Create UserProfile API endpoint
1. Write test: tests/api/users.test.ts — test that GET /api/users/:id returns user object
2. Run test → FAIL (404, route not found)
3. Add route handler in src/api/users.ts:
   app.get('/api/users/:id', async (req, res) => {
     const user = await db.users.findById(req.params.id);
     if (!user) return res.status(404).json({error: 'Not found'});
     return res.json(user);
   });
4. Run test → PASS
5. git add ... && git commit -m "feat: add GET /api/users/:id endpoint"

### Task 2: ... (continue)
```

## Transition
When the plan is approved, invoke ONLY one of:
- `subagent-driven-development` (preferred if subagents are available)
- `executing-plans`
