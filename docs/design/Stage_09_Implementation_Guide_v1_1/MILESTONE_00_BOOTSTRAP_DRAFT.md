# Milestone M00 — Clean Project Bootstrap (Draft for Codex)

**Status:** REVIEW DRAFT; requires explicit user authorization before creating or editing any files.  
**Owner choice:** Start the Pokémon Blue agent **from scratch**; no audit for legacy code reuse or migration.

## Authority and purpose

Read the Stage 08 v1.1 master specification, Stage 09 v1.1 implementation guide and agreed observation-policy restrictions. Establish a new clean Python project that is safe to develop independently of previous experiments. Historical failure cases are requirements for regression tests, not source code or routes to copy.

## Scope

- Confirm user-authorized **new repository path** and Git initialization preference; record working location/version information without assuming paths.
- Establish minimal Python/uv metadata and a test runner; pick PyBoy candidate for M01 validation, not as proven compatibility.
- Point to locally supplied owned Pokémon Blue ROM using ignored local config. Record SHA-256 and edition/language if verifiable without distributing bytes. Never commit ROMs, saves or secrets.
- Create minimal `.gitignore` for `.env`, ROMs, `.sav`, emulator states, `runs/`, `checkpoints/` and local artifacts; check that it does not accidentally hide intended source files.
- Recommend only the first small source/test files needed for M01. Add a short `AGENTS.md` if it materially improves Codex behavior.
- Produce `BOOTSTRAP_REPORT.md` listing verified new repo path, branch/status, environment, local assets protections, open assumptions, and a bounded M01 proposal.

## Explicit exclusions

Do not read or copy the previous application's code to derive the new design. Do not change or delete the prior project, `.git`, save states, ROMs or old configuration. Do not execute emulator gameplay, send paid model requests, create branches without approval, or launch future milestones.

## Acceptance

A new clean project root with documented minimal setup (if creation approved), safe asset references, and a reproducible *proposed* M01 test command. Report what was performed and what has **not** yet been tested. If the path or write permission is uncertain, stop affected work with a specific request; do not modify the old project instead.

## Final report format

- Verified new project path and Git state
- Files created or changed
- Python/uv/PyBoy candidates and evidence
- ROM/asset protection statement (hash only, no bytes)
- Actual commands and exit codes
- Unverified risks and proposed M01 gate
- Confirmed no legacy repo changes and no paid model calls
