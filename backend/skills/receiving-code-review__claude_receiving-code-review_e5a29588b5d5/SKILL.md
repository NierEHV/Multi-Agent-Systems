---
name: receiving-code-review
description: Use when you receive code review feedback. Process review comments systematically, address each finding, and confirm resolution before re-submitting.
---

# Receiving Code Review

Process review feedback methodically — acknowledge, address, verify.

## When to Use
- You receive a code review from `requesting-code-review`
- A human provides review feedback
- Any reviewer has flagged issues in your code

## Process

### 1. Acknowledge Every Finding
For each issue in the review:
- Read and understand the feedback
- If anything is unclear, ask for clarification before making changes
- Acknowledge each finding explicitly — never silently skip an issue

### 2. Prioritize by Severity

**Must fix now:**
- CRITICAL: Security, data loss, crashes
- HIGH: Broken functionality, spec violations

**Should fix now:**
- MEDIUM: Maintainability, missing edge cases

**Optional:**
- LOW: Style, naming preferences

### 3. Address Each Issue
For each finding:
1. Write a failing test that reproduces the issue (if applicable)
2. Implement the fix
3. Verify the test passes and all other tests still pass
4. Commit with a message referencing the review finding

### 4. Verify No Regressions
- Run the full test suite
- Manually verify the fix works end-to-end where appropriate
- Check that the fix doesn't introduce new issues

### 5. Respond to Reviewer
For each finding, report:
- **FIXED:** What was changed and why
- **WON'T FIX:** Clear reasoning (not just "too hard")
- **DEFERRED:** When it will be addressed (file a follow-up issue)

### 6. Re-request Review
After all fixes are applied:
- Summarize all changes made
- Highlight any decisions that differ from the reviewer's suggestion
- Request re-review

## Anti-Patterns
- Ignoring findings you disagree with (argue with reasoning, not silence)
- Fixing things not mentioned in the review (scope creep)
- Rushing fixes without proper testing
- Getting defensive — reviews are about code quality, not personal judgment
