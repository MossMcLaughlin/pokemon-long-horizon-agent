# Stage 09 — Revision and Integration Notes (v1.1)

**Owner decisions implemented:** new-from-scratch implementation; explicit navigation smoke test before starter; only broad defeat-Champion objective during main gameplay; passive milestone recognition for starter/first win/parcel/capture; Agent-triggered metric snapshot + coherent savestate on milestones.

## Changes from v1.0

| Prior choice | Current rule | Reason |
|---|---|---|
| `D09-01` legacy read-only audit / decide reuse | `D09-01` fresh clean-project bootstrap; do not import legacy source | Owner expressly prefers no inherited code/architecture |
| M05 obtain starter directly | M05 building-to-building autonomous navigation test | Prove core agent autonomy/navigation first |
| M06 learned nav after starter | Basic nav in M04–M05; deeper route recovery M08 | Navigation is prerequisite, not deferred until after a starter |
| Starter/parcel/capture as potentially directed goals | Progress *events* recognized during broad game-completion objective | No implicit walkthrough by milestone design |
| Milestone metrics periodically saved in generic logs | Agent-recognized milestone triggers current counters and coordinated checkpoint through Runner | Prevent hallucinated counters and mismatched save files |
| M00 Audit handoff | M00 Bootstrap handoff | No old-code audit needed |

## Integration requirements

- Stage 08 v1.1: declare broad objective vs directed smoke test and milestone candidate contract; update checkpoint metrics and early gates.
- Stage 07 v1.1: add T07-23..26 for building transition, milestone persistence, metrics accounting and broad objective integrity.
- Stage 01 calls starter the first *gameplay* milestone, which remains true; M05 is an earlier **engineering smoke test**, not a change to that product requirement.
- Stage 03 O1-NAV permissions, Stage 04 mechanical contract and Stage 06 learned mapping/battle intelligence are unchanged.

**Not tested:** no local repository, ROM, PyBoy, model call or autonomous run was executed. Examples and test requirements are specifications, not claims of passing.
