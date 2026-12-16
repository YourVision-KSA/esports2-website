# Lessons learned

Shared by the whole team. Read at the start of every task. Only the owner approves
additions (proposed by hr-performance after a retrospective).

## From the Your Vision project (October–November 2026)

### Working with the owner
- Yousef prefers lean scope. When he asks for something large, propose the small version
  that solves the real problem first; he rejected a 60-day attendance design for a
  two-feature version.
- He judges by looking. Before saying anything visual is ready, open it in his real
  browser. A stale browser cache once made a good build look broken: on localhost, tell
  him Cmd+Shift+R.
- Keep the bold elements he already liked when redesigning (a large brand stroke, a
  rotating works showcase, a headline that makes a promise). Removing them read as a
  downgrade.
- He dislikes anything that looks machine-made: decorative English section numbers,
  oversized outlined numerals, generic monochrome layouts.
- Chat summaries in English; documents and files he shares in professional Arabic.

### Process
- Big multi-agent runs (14+ agents) produced slower and flatter work than a team of two
  or three plus a real look at the result. Spend agents on verification, not on volume.
- Adversarial verification works: in the security assessment a second reviewer refuted a
  plausible finding, and independent reviews of fixes caught real defects the fixers missed.
- Final Arabic before translation: translating copy that later changes doubles the work.
- When two agents edit in parallel, give each its own git worktree and its own test
  database; list the files each one owns.
- A deploy that changes dependencies can make a small server slow for about ten minutes;
  deploy at quiet hours and wait before judging.

### Truthfulness
- Copy must match what the system really does. Two audits found pages promising that
  payment reserves equipment while no payment flow existed.
- No invented company facts; leave the sentence complete without them and ask.

### Security
- The tests that matter fail without the fix. Write the test, break the fix, watch it
  fail, restore.
- Check secret-field lookups in admin interfaces, session binding of pending 2FA, and
  search_path in database trigger functions; all three were real findings.
