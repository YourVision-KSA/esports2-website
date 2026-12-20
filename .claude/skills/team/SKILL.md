---
name: team
description: Start Yousef's standing team on the current project for a goal — the project-manager plans, assigns to leads and specialists, verifies, and delivers.
argument-hint: "[goal]"
disable-model-invocation: true
---

Goal from the owner: $ARGUMENTS

Run this project with the standing team (roster in `.claude/team/ROSTER.md`, rules in
the `team-playbook` skill, lessons in `.claude/team/LESSONS.md`).

1. Read the project's README / CLAUDE.md / docs and the roster and lessons.
2. If the goal is unclear or there is a real decision only the owner can take, ask one
   short question first; otherwise proceed.
3. Delegate to the `project-manager` subagent with a complete brief: the goal, what you
   learned about the project, constraints (no deploys, deletions, publishing or account
   changes without the owner's yes; separate git worktrees for parallel edits), and what
   "done" means.
4. When it reports, check the result yourself: open the changed code, run the tests, and
   look at anything visual in the owner's real browser.
5. Report to the owner in English: what was done, evidence, what was not done, decisions
   for him. Keep it short.
6. Ask the `hr-performance` subagent for a short retrospective and show the owner its
   proposed lessons for approval.
