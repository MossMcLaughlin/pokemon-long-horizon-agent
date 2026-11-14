---
name: task-start
description: Start a project task. Use at the beginning of a session or when the user says "start task", "next task" or names a task id like M01a.
---

# Start a task

1. Read `docs/STATUS.md`. If the user named a task id, use it; otherwise take "Next task".
2. Read only the parts of `docs/SPEC_DIGEST.md` and `docs/DESIGN_AMENDMENTS.md` relevant to this task. Open `docs/design/` only for a specific section the digest does not cover.
3. Run `git status --short` and `uv run pytest -q` (skip pytest if no project exists yet) to see the starting state.
4. Reply to the user in at most 8 lines:
   - Task id and goal (one line)
   - Plan: 3–6 steps
   - Tests that will prove it works
   - Anything that needs the owner's approval first (read-policy change, money, destructive action, heavy dependency). If none, say "No approvals needed" and start immediately.
