---
name: team-train
description: Develop Yousef's team — research new practices and market changes, then have the trainers turn them and recent reviews into exercises and proposed improvements.
argument-hint: "[optional focus, e.g. security or Arabic copy]"
disable-model-invocation: true
---

Focus (optional): $ARGUMENTS

1. Ask the `talent-researcher` subagent for current practices and changes relevant to the
   team's work (and to the focus, if given), with sources, written to
   `.claude/team/training/`.
2. Ask the matching trainers (`engineering-trainer`, `security-trainer`,
   `design-trainer`, `content-trainer`) to turn that research and the latest reviews in
   `.claude/team/reviews/` into practice exercises and proposed checklist lines.
3. Ask the `ai-writing-coach` to add before/after writing examples from recent work.
4. Present the proposed changes to the owner as a short list; apply only what he approves,
   then commit in `.claude/team` with git.
