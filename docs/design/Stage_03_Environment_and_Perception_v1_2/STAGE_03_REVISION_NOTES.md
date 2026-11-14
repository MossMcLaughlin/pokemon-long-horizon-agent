# Stage 03 revision notes — v0.1 to v1.2

**Change authority:** User approved read-only numeric map ID/player X/Y on 3 Nov 2026 and narrowly projected on-demand read-only party/bag/money on 4 Nov 2026. Semantic location labels/routes remain Agent-owned, and all hidden-state restrictions continue to apply.

## Changes made

1. **Policy:** Introduced `O1-NAV` as the narrowly approved navigation extension. The earlier O1 candidate and O0 comparison remain documented. No collision/full-map/warp/NPC metadata access is implied.
2. **Data provenance:** Added the exact approved tuple `(map_id, x, y)` as a typed, read-only, map-local observation with ROM profile, frame, run/epoch and an explicit validity status.
3. **ROM caution:** Referenced `wCurMap`, `wXCoord`, and `wYCoord` from the published game source without asserting their offsets work on the user's particular ROM; added validation and fail-closed behavior.
4. **Memory ownership:** Clarified that only Agent memory attaches semantic names, NPC/building identities, explored edges, known paths, door connections and suspended plans to observed IDs/coordinates.
5. **Lean perception:** Removed any assumption that a screenshot must be written to disk or a VLM called every step; frame regions and local decoders are used on demand. No visual SLAM required by main policy.
6. **Controller-facing feedback:** Allowed verified before/after position deltas to inform movement and transitions, while preserving uncertainty during warps, battle interruptions and scripted sequences.
7. **More examples:** Added learned-route interruption/resumption and naming-screen/novel entity examples.
8. **Testing:** Added ENV-T14 for coordinate/profile correctness and transition consistency, and ENV-T15 for semantic learning and route resumption without forbidden metadata.
9. **Integration:** Updated the source matrix, candidate schema, policy enforcement, evaluation comparison, decision log, open questions, amendments and Stage 04 handoff.
10. **Resource approval in v1.2 (AM03-05):** On-demand party/bag/money reads **without menu navigation** are now owner-approved through an explicit filtered read-only projection. No unsolicited resource dumps or broad stats are allowed. ENV-T08/T10/T11 verify fields, timing and absence of leakage.
11. **Amendment ID reconciliation:** v1.1 called a second navigation clarification `AM03-05`. Its substance is consolidated under `AM03-02` and `D03-04`; `AM03-05` now uniquely identifies the owner-approved 4 Nov resource amendment.
12. **Unchanged restrictions:** No gameplay memory writes, collision maps, hidden event flags, unseen dialogue, map-name/constants lookup, warp destinations, RNG, unrevealed enemy data or raw mutable wrapper access.

## Status

This is an updated **research-stage domain specification**, not verified implementation. It preserves original Stage 03 research content and all original 13 validation protocols. Numeric navigation and projected on-demand player resources are policy-approved; reader correctness, normalization and architecture claims still require experiments.
