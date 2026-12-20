---
name: team-retro
description: Run a retrospective on how Yousef's team performed on the work just finished, and propose improvements to the agents and shared lessons for his approval.
argument-hint: "[project or task name]"
disable-model-invocation: true
---

Project: $ARGUMENTS

1. Ask the `hr-performance` subagent to review the finished work: what each involved
   agent did well and badly, repeated mistakes, and proposed changes (LESSONS.md lines,
   agent-file edits quoting exact lines, training tasks). It writes the review to
   `.claude/team/reviews/`.
2. Show the owner the proposed changes as a short numbered list.
3. Apply only the ones he approves to `.claude/team/LESSONS.md` and
   `.claude/team/agents/`, then commit in `.claude/team` with git
   (`git add .claude && git commit -m "<summary>" (on a branch, then a PR)`).
