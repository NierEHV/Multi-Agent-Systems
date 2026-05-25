---
name: verification-before-completion
description: Use after making any code change. Verify the change actually works before telling the user it's done. Check tests pass, the feature works, and no regressions exist.
---

# Verification Before Completion

Never claim something works without checking it actually works.

## When to Use
- After implementing any code change
- Before marking a task as complete
- Before telling the user "this is done"
- After fixing a bug

## The Iron Law
**YOU MUST VERIFY BEFORE CLAIMING COMPLETION.** If you haven't verified, you haven't finished.

## Verification Checklist

### 1. Tests Pass
- [ ] The specific test for the change passes
- [ ] The full test suite passes (no regressions)
- [ ] Test output is clean (no errors, no unexpected warnings)

### 2. Feature Works
- [ ] The change does what the design/plan says it should
- [ ] Edge cases from the design are handled
- [ ] Error cases return appropriate errors (not crashes)

### 3. No Regressions
- [ ] Existing functionality is not broken
- [ ] Related features still work
- [ ] No new warnings or errors introduced

### 4. Code Quality
- [ ] No leftover debugging code (console.log, print, etc.)
- [ ] No commented-out code without explanation
- [ ] No TODO markers that should be resolved
- [ ] Types are correct and complete

### 5. Git Clean
- [ ] All changes are committed
- [ ] Commit messages are descriptive
- [ ] No accidentally staged files

## Verification Methods

**By priority:**
1. **Automated tests** — most reliable, fastest
2. **Build** — confirms compilation/bundling succeeds
3. **Runtime check** — run the app and observe behavior
4. **Lint/type-check** — catch static errors

## When Verification Fails
- Do NOT mark the task as complete
- Do NOT tell the user "it should work"
- Fix the issue and verify again
- If the fix isn't obvious, use systematic-debugging

## Anti-Patterns
- "The code looks right, it should work" — verify, don't assume
- "Tests pass locally, so we're good" — check the full suite
- "I only changed one line" — verify anyway
- Skipping verification because "it's simple" — simple things break too
