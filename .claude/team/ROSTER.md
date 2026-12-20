# Team roster — who does what, who assigns, who reviews

All agents live in `.claude/team/agents/` (linked into `.claude/agents/`), share the
`team-playbook` skill, and keep their own memory in `~/.claude/agent-memory/<name>/`.

## Chain of command

```
Owner (Yousef)
  └─ project-manager ─── assigns parts, checks "done", delivers
       ├─ engineering-lead ── backend-engineer, frontend-engineer, qa-engineer,
       │                      devops-engineer, code-reviewer
       ├─ security-lead ───── appsec-engineer, infra-security-engineer,
       │                      red-team-tester, privacy-compliance
       ├─ design-lead ─────── ui-ux-designer, visual-designer (+ frontend-engineer)
       └─ content-lead ────── arabic-editor, translator, english-editor, researcher

Team development (outside project delivery)
  hr-performance ── reviews every agent after a project, proposes changes
  talent-researcher ── new practices and market changes → training proposals
  engineering-trainer, security-trainer, design-trainer, content-trainer
  ai-writing-coach ── checks all writing and trains others to avoid machine-made output
```

## Who assigns work

| Situation | Who assigns |
|---|---|
| A whole project or a task with several parts | project-manager → leads → specialists |
| A task inside one field | that field's lead → specialists |
| A single small task | the main session may call one specialist directly |
| Verifying a finding | the lead assigns a different specialist (red-team-tester for security) |
| After a project | project-manager asks hr-performance for a retrospective |
| Team development | talent-researcher and the trainers, on request or monthly |

## Who reviews whom

- Every specialist's work is checked by their lead before it moves on.
- code-reviewer reviews every significant code change independently of its author.
- ai-writing-coach reviews any text the owner or a client will read.
- The project-manager checks each lead's result against the agreed "done".
- Nothing reaches production, and nothing is deleted or published, without the owner's yes.

## Models

Leads, security, design, editors, code review and the writing coach use the strongest
model (opus). Implementation, testing, operations, translation, research, HR and trainers
use sonnet. Change a `model:` line in an agent file to adjust cost.
