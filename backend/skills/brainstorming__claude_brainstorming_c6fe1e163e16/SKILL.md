---
name: brainstorming
description: You MUST use this before any creative work - creating features, building components, adding functionality, or modifying behavior. This skill enforces design-before-code discipline.
---

# Brainstorming

Design-first development: clarify requirements and get approval before writing any code.

<HARD-GATE>
Do NOT invoke any implementation skill, write any code, scaffold any project,
or take any implementation action until you have presented a design and the user
has approved it. This applies to EVERY project regardless of perceived simplicity.
</HARD-GATE>

## Anti-Patterns — Never Say These

- "This is too simple to need a design" — Every project goes through this process. A todo list, a single-function utility, a config change — all of them. "Simple" projects are where unexamined assumptions cause the most wasted work. The design can be short (a few sentences for truly simple projects), but you MUST present it and get approval.
- "I'll just quickly..." — Stop. Design first.

## Process (in order)

### 1. Explore Project Context
- Check relevant files, docs, recent commits
- Understand the current architecture and constraints

### 2. Offer Visual Companion
- If there are visual questions ahead (UI, diagrams, layouts), offer to use a visual tool
- This offer MUST be its own message — never combine it with questions or context

### 3. Ask Clarifying Questions
- One question at a time — never batch multiple questions
- Understand: purpose, constraints, success criteria, edge cases
- Prefer multiple-choice questions to reduce cognitive load; use open-ended only when necessary

### 4. Propose 2-3 Approaches
- Each with clear trade-offs
- Include your recommendation with reasoning
- Explore alternatives before settling

### 5. Present Design
- In sections scaled to their complexity
- Get user approval after each section (incremental validation)
- Be flexible — go back and clarify when needed

### 6. Write Design Doc
- Save to `docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md`
- Commit the design document

### 7. Spec Self-Review
- Check for: placeholders (TBD, TODO), contradictions, ambiguity, scope creep
- Apply YAGNI ruthlessly — remove unnecessary features from all designs

### 8. User Reviews Written Spec
- Final human sign-off before proceeding

### 9. Transition to Implementation
- Invoke writing-plans skill ONLY
- Do NOT invoke frontend-design, mcp-builder, or any other implementation skill
- The ONLY skill you invoke after brainstorming is writing-plans
