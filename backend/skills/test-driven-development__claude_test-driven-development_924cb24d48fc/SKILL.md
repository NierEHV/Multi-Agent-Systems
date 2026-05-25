---
name: test-driven-development
description: Use when implementing any production code. Enforces strict RED-GREEN-REFACTOR cycle. Do NOT use for design docs, brainstorming, or non-code artifacts.
---

# Test-Driven Development

The Iron Law: **NO PRODUCTION CODE WITHOUT A FAILING TEST FIRST.**

## RED-GREEN-REFACTOR Cycle

### RED — Write One Failing Test
- Write ONE minimal failing test that shows what should happen
- The test should be the simplest thing that demonstrates the missing functionality
- Run the test and verify it FAILS (not errors) for the EXPECTED reason
- If the test passes immediately, you wrote the production code first — STOP and start over
- If the test errors rather than fails, fix the test setup

### GREEN — Write Minimal Implementation
- Write the SIMPLEST code to pass the test
- Do NOT add features beyond what the test demands
- Do NOT refactor during green phase
- Do NOT "improve" the code or add abstractions
- Run ALL tests and verify they pass with pristine output
- If other tests break, fix the regression before proceeding

### REFACTOR — Clean Up After Green Only
- Only refactor AFTER all tests are green
- Remove duplication
- Improve names for clarity
- Extract helpers where genuinely shared
- Keep ALL tests green during refactoring
- Do NOT add new behavior during refactor phase

## Critical Principles

### Violating the letter IS violating the spirit
"Just this once" rationalizations are the start of erosion. The rules exist because they work.

### One test at a time
Write one test → make it pass → refactor → repeat. Never write multiple failing tests at once.

## Red Flags — STOP and Start Over If:

- You wrote code before a test exists
- You wrote a test after the implementation
- The test passes immediately without any implementation
- You can't explain why a test fails
- You're "adding tests later" or "testing after"
- You think "this is too simple to need a test"
- You're rationalizing "just this once"

## When Tests Are Hard To Write

If a test is genuinely hard to write:
1. This usually indicates a design problem
2. Consider whether the code under test should be refactored for testability
3. Ask: can this be split into smaller, more testable units?
4. Present the challenge to the user and discuss options

## Commit After Each GREEN

After each test passes: `git commit` with a message describing what was added. This creates a granular, bisectable history.

## Final Rule
Production code → a test exists and failed first. Otherwise → not TDD. No exceptions without explicit permission from your human partner.
