---
name: systematic-debugging
description: Use when encountering bugs, crashes, test failures, or unexpected behavior. Structured debugging methodology: reproduce, isolate, hypothesize, fix, verify. Do NOT guess fixes.
---

# Systematic Debugging

Reproduce first. Isolate the cause. Then fix.

## When to Use
- A test is failing
- The app crashes or throws errors
- Unexpected behavior is observed
- A regression is reported
- Before writing any fix

## The Iron Law
**NEVER FIX WHAT YOU DON'T UNDERSTAND.** If you can't explain the root cause, you haven't finished debugging.

## Process

### 1. Reproduce
- Get the exact error message or unexpected output
- Find the minimal steps to reproduce consistently
- Reproduce in isolation if possible (single test case, minimal script)
- If you can't reproduce, document what you tried and ask for help

### 2. Minimize
- Reduce the reproduction to the smallest possible case
- Remove code that doesn't affect the bug
- Simplify inputs, data, and configuration
- A minimal reproduction is the best debugging tool

### 3. Instrument
- Add targeted logging or debugging output at the suspected fault point
- Use assertions to check invariants
- Trace data flow from input to failure point
- Check: state at each step, types, null/undefined, race conditions

### 4. Hypothesize
- Form a specific hypothesis: "X is happening because Y at location Z"
- Predict what would confirm or refute the hypothesis
- Test the simplest hypothesis first
- If wrong, update your understanding and form a new hypothesis
- Do NOT throw random fixes at the problem

### 5. Fix
- Write a test that reproduces the bug (if one doesn't exist)
- Verify the test fails
- Apply the minimal fix
- Verify the test passes
- Verify no regressions (full test suite)

### 6. Explain
- Can you explain the root cause in one clear sentence?
- Can you explain why the fix is correct?
- If not, go back to step 4

## Anti-Patterns
- "I'll just try changing this and see what happens" — guessing, not debugging
- Fixing symptoms instead of root causes
- Adding workarounds instead of proper fixes
- Not writing a regression test
- Moving on after the error disappears without understanding why
