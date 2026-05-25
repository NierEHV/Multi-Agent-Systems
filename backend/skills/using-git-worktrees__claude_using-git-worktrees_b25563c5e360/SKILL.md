---
name: using-git-worktrees
description: Use before starting implementation work. Creates isolated git worktrees on new branches to keep main clean and enable parallel work. Should be used automatically by writing-plans.
---

# Using Git Worktrees

Create isolated workspaces for each development task.

## When to Use
- Before starting any implementation work
- When you need to work on a feature in isolation
- When you might need to switch contexts quickly
- Before any task that modifies files

## Why Worktrees
- **Isolation:** Each feature in its own directory, own branch
- **Parallel work:** Work on multiple features without stashing
- **Clean main:** Main branch stays untouched
- **Easy cleanup:** Delete the worktree when done, no lingering branches
- **Safety:** Can't accidentally commit to main

## Process

### 1. Create Worktree
```
git worktree add -b feature/<description> .worktrees/<description>
```
- Branch name: `feature/<short-description>` or `fix/<short-description>`
- Worktree path: `.worktrees/<short-description>`
- `.worktrees/` is gitignored — these are temporary

### 2. Switch to Worktree
Work in the worktree directory. Your main project stays untouched.

### 3. Work Normally
- Make commits, run tests, everything as usual
- All changes are isolated to the feature branch

### 4. Clean Up
When done (after finishing-a-development-branch):
```
git worktree remove .worktrees/<description>
```
Or to keep the branch but remove the directory:
```
git worktree remove .worktrees/<description> --keep-branch
```

## Important Rules
- **Never** work directly in `.worktrees/` without using `git worktree add`
- **Only** remove worktrees created by superpowers (inside `.worktrees/`)
- **Never** remove worktrees you didn't create
- **Always** commit or stash changes before removing a worktree

## Prerequisites
- Git repository
- No uncommitted changes in main (or stash them first)

## Troubleshooting
- "already checked out" → the branch is in use elsewhere; pick a different branch name
- "would be overwritten" → you have local changes; commit or stash first
- Can't remove → there are uncommitted changes; commit or discard them first
