---
name: finishing-a-development-branch
description: Use after all plan tasks are complete and review is passed. Verify everything, decide whether to merge/PR/keep/discard, and clean up. Invoked automatically by executing-plans and subagent-driven-development.
---

# Finishing a Development Branch

Complete the development cycle: verify, decide, clean up.

## When to Use
- All tasks in the plan are complete
- Code review has passed
- You're ready to integrate changes into the main branch

## Process

### 1. Final Verification
- [ ] All tests pass (run the full suite, not just tests you wrote)
- [ ] No linting errors or warnings
- [ ] Build succeeds (if applicable)
- [ ] The design document requirements are all met
- [ ] No leftover debugging code, console.log, or temporary files
- [ ] Documentation is updated (README, API docs, etc.)

### 2. Check Git Status
- Review `git status` — any unexpected files?
- Review `git diff main...HEAD` — is the diff what you expect?
- Check commit history — are messages descriptive and atomic?

### 3. Present Options to Human

**If on a feature branch (has commits ahead of main):**
| Option | Action |
|--------|--------|
| **Merge** | Merge into main branch |
| **Create PR** | Push and create a pull request |
| **Keep** | Leave the branch as-is for now |
| **Discard** | Delete the branch and its changes |

**If on detached HEAD or no branch to merge from:**
| Option | Action |
|--------|--------|
| **Create branch & PR** | Create a branch from current commits, push, create PR |
| **Keep** | Leave as-is |

### 4. Execute Decision
- Merge: `git checkout main && git merge <branch>`
- PR: `git push -u origin <branch> && gh pr create`
- Keep: Do nothing, report status
- Discard: `git checkout main && git branch -D <branch>`

### 5. Clean Up Worktrees
- Only clean worktrees inside `.worktrees/` that were created by superpowers
- Run `git worktree list` to see active worktrees
- Remove worktrees that are no longer needed: `git worktree remove <path>`

### 6. Final Report
Summarize:
- What was built
- Branch and merge/PR status
- Any follow-up items or deferred work
- Cleanup performed
