# Pokémon Agent — Coding Milestone Handoff Template

**Status:** TEMPLATE — fill using the newly bootstrapped project; this document alone does not authorize code changes.

## A. Authority and current state

- **Milestone ID / title:** `M__ / ...`
- **Human authorization:** `approved by ... / date ... / scope ...` or `NOT YET APPROVED`
- **New repository root and current branch:** `<verified>`; **Git status:** `<paste concise status>`; **legacy project remains untouched:** `<yes/no>`
- **Applicable specs:** `MASTER_TECHNICAL_SPEC.md` sections `<...>`; decisions `<IDs>`; Stage 07 tests `<T07-..>`
- **Dependencies / completed prerequisite gates:** `<evidence references>`
- **ROM/PyBoy profile:** `<ROM SHA-256 / edition/language if known / PyBoy+Python version>` or `not required`
- **Current verified baseline:** `<command + outcome + evidence reference, or unknown>`

## B. Specific scope

- **Objective and user-visible outcome:** `<one short paragraph; not just code files>`
- **In scope:** `<explicit behavior and the code areas that may be edited>`
- **Out of scope:** `<related work forbidden for this milestone>`
- **Non-negotiable invariants:** single Runner writer; approved O1-NAV-v1.2 only; valid observation/action ref; finite actions; no hidden game mutation; no training/LangGraph/route script.
- **Inputs, fixtures and available sample states:** `<verified local paths or fixture IDs; no ROM bytes>`
- **Known risks / unproven assumptions:** `<list; assign targeted spike if material>`
- **Model/API requirements, if any:** `<provider role, budget, approved spend cap, fallback>`; otherwise `no paid inference`

## C. Acceptance contract

- **Goal type:** `directed capability test` (M05 only), `broad beat-the-game objective`, or `mechanical regression` — never silently substitute one for another.
- **Milestone event behavior (if applicable):** Agent evidence reference → candidate report → runtime metric snapshot → safe committed checkpoint → verification status; do not treat a goal list as an injected gameplay plan.

| Criterion ID | Observable pass condition | Verification command/scenario | Evidence artifact | Result |
|---|---|---|---|---|
| `<T07-XX>` | `<required behavior>` | `<actual audited command>` | `<trace/log/frame/fixture>` | `NOT RUN` |
| `<custom ID if needed>` | `<required behavior>` | `<actual audited command>` | `<trace/log/frame/fixture>` | `NOT RUN` |

- **Required negative/failure case:** `<e.g. unknown menu cursor stops without A>`
- **Expected exit gate:** `<what is truly demonstrated; say what is NOT demonstrated>`
- **Rollback:** `<safe mechanism preserving ROM/saves/Git history>`
- **Stop/escalation triggers:** `<inaccurate observation, stale input, budget, destructive risk, contract contradiction>`

## D. Execution instructions to Codex

1. Read `AGENTS.md`, `README.md`, approved master spec, accepted decisions, this milestone, verification record and `git status` before editing. Do not rely on unstated previous chat context.
2. Restate goal, scope, currently observed state, risk and tests. Do not assume paths or commands until verified.
3. Make the smallest coherent change. Preserve existing unrelated files/assets/working behavior. Do not create branches, commits, push, clean/reset or modify settings without authorization.
4. Run focused unit/contract tests, applicable PyBoy fixture, then short end-to-end scenario **only if required by this milestone**. Record commands, exit codes, manifest and evidence.
5. If blocked or wrong, find earliest divergence. Level A/B fixes may proceed if bounded; Level C needs approval, Level D stops. No arbitrary A-spamming or silent requirement change.
6. Report results in section E. Stop after the authorized milestone; do **not** begin the next one automatically.

## E. Final report (fill after work, not before)

- **Status:** `PASS | PARTIAL | FAILED | BLOCKED`
- **Changed files / Git status:** `<...>`
- **What works now / verified by:** `<...>`
- **Acceptance results:** `<table with command, actual output summary, evidence path>`
- **Tests or emulator scenarios not run:** `<... and why>`
- **Measured ROM/PyBoy profile / frames/input results:** `<... or not applicable>`
- **Model calls, usage, price-source and expense:** `<reported | estimated | unknown | none>`
- **Observed failures and earliest divergence:** `<...>`
- **Deviations A/B/C/D and approvals:** `<...>`
- **Policy/asset protection check:** `<...>`
- **Rollback and remaining risks:** `<...>`
- **Recommended next milestone:** `<proposal only; do not start>`

**Completion means evidenced acceptance, not code written or a clean exception trace.**
