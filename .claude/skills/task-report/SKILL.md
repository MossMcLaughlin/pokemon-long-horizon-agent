---
name: task-report
description: Finish a project task. Use when a task's work is done or blocked, or when the user says "report", "wrap up" or "finish task".
---

# Finish a task

1. Run `uv run pytest -q`. If anything fails, either fix it or report the task as PARTIAL/BLOCKED. Never call untested work done.
2. If any engineering decision deviated from or filled a gap in the design, append an entry to `docs/DECISIONS.md`.
3. Update `docs/STATUS.md`: fill verified facts, set "Next task", adjust the planned task list if needed, update the date. Keep it under ~2 pages.
4. If tests pass: `git add -A`, check `git status` shows no ROM, state or `.env` file staged, then `git commit -m "<task id>: <summary>"`. Never push.
5. Reply with this report, at most 15 lines:

```
Task: <id> — <title>
Status: DONE | PARTIAL | BLOCKED (<reason>)
What works now: <1–3 lines>
Tests run: <command> → <result>; not run: <what and why>
Decisions I made: <bullets with D-ids, or "none">
Needs owner: <approvals or questions, or "nothing">
Next: <next task id and one-line goal>
Commit: <short hash>
```
