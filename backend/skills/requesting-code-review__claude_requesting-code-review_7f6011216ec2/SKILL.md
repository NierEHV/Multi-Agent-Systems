---
name: requesting-code-review
description: Use after implementing a plan's tasks and before merging. Performs adversarial code review against the plan and design document. Do NOT use for reviewing code that has no corresponding plan.
---

# Requesting Code Review

Adversarial code review against the plan — find what the implementer missed.

## When to Use
- All tasks in a plan are marked complete
- Before invoking finishing-a-development-branch
- Before merging or creating a PR

## Review Process

### 1. Load Context
- Read the original design document
- Read the approved plan
- Review the git diff of all changes

### 2. Spec Compliance Review
Check against the plan and design:
- Every requirement → corresponding implementation?
- Every task → verified complete?
- Edge cases from design → handled?
- No extra features beyond the spec?

### 3. Code Quality Review
- **Correctness:** Edge cases, error handling, logic flaws, race conditions
- **Security:** Injection vectors, auth/authz issues, data exposure, input validation
- **Maintainability:** Clear naming, appropriate complexity, no dead code
- **Performance:** Unnecessary work, N+1 queries, memory leaks, blocking operations
- **Test Quality:** Tests actually verify behavior, not just coverage metrics; edge cases tested

### 4. Severity Grading

| Severity | Definition | Action |
|----------|-----------|--------|
| **CRITICAL** | Security vulnerability, data loss, crash | Must fix before merge |
| **HIGH** | Broken functionality, spec violation | Must fix before merge |
| **MEDIUM** | Maintainability issue, missing edge case | Should fix, file follow-up if deferred |
| **LOW** | Style, naming, minor improvement | Optional, at author's discretion |

### 5. Report Format
```
## Review Summary
[2-3 sentences on overall quality and readiness]

## Issues Found

### CRITICAL
- [Issue description with file:line reference and fix suggestion]

### HIGH
- [Issue description with file:line reference and fix suggestion]

### MEDIUM
- [Issue description with file:line reference]

### LOW
- [Issue description]

## Spec Coverage
- Requirement X: [COVERED / PARTIAL / MISSING]
- Requirement Y: [COVERED / PARTIAL / MISSING]

## Verdict
[MERGE READY / NEEDS FIXES (list which severity levels)]
```

## Anti-Patterns
- "LGTM" without detailed review
- Only reviewing style/formatting
- Approving code that doesn't match the spec
- Reviewing your own code — always use a fresh subagent
