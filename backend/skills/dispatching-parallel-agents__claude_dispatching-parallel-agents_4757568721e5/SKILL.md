---
name: dispatching-parallel-agents
description: Use when you have multiple independent research tasks, lookups, or read-only investigations that can run concurrently. Do NOT use for implementation tasks that depend on each other.
---

# Dispatching Parallel Agents

Run independent subagent tasks concurrently for faster results.

## When to Use
- Multiple independent research questions
- Parallel file lookups across different directories
- Independent code analysis tasks
- Any set of read-only tasks that don't depend on each other

## When NOT to Use
- **Implementation tasks** — these are sequential; each builds on the previous
- **Tasks with dependencies** — if task B needs task A's output, run them sequentially
- **Tasks that modify the same files** — will cause conflicts
- **When you need to review results before deciding next steps**

## Process

### 1. Identify Independent Work
Scan your current situation for tasks that:
- Are read-only (no file modifications)
- Don't depend on each other's results
- Can be described in a self-contained prompt
- Have clear, independent deliverables

### 2. Group and Dispatch
- Group related queries into batches
- Write clear, self-contained prompts for each subagent
- Include: what to look for, where to look, what format to return
- Dispatch all in a single message with multiple Agent tool calls

### 3. Synthesize Results
- Read all results before acting on them
- Cross-reference findings for consistency
- Identify conflicts or gaps between results
- Synthesize into a coherent response for the user

## Example Patterns

### Good: Parallel Research
```
"Research project structure" → Explore agent
"Research testing patterns" → Explore agent
"Research API endpoints" → Explore agent
```
All three are independent and read-only.

### Bad: Parallel Implementation
```
"Add login endpoint" → Subagent 1
"Add login UI" → Subagent 2
```
The UI depends on the endpoint definition — these must be sequential.

## Model Selection
- Use cheap/fast models for simple searches
- Use capable models for analysis tasks
- Match model to task — don't overprovision

## Reporting
When results come back, present them as:
1. Summary of findings
2. Cross-cutting insights
3. Any conflicts or gaps found
4. Recommended next steps
