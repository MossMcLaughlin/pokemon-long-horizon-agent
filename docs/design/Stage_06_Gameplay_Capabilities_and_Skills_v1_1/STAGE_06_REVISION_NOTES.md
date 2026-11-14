# Stage 06 Revision Notes — v1.1

**Supersedes:** Stage 06 v0.1 for downstream use. **Date:** 4 November 2026.

| Previous draft | Revised design | Authority |
|---|---|---|
| Generic frontier exploration for unfamiliar terrain | Goal-aligned frontier selection; retain other branches as untraversed leads to revisit only when relevant | Owner feedback, D06-09 |
| Battles often documented through encounter summaries | Selective semantic memory: meaningful trainer/loss/novel facts retained; routine wild encounters primarily update resources and event logs | Owner feedback, D06-10 |
| Party/bag/money reads pending approval | Approved UI-equivalent filtered player resource reads on demand, with validation and UI fallback | Owner policy decision, D06-05 / AM03-05 |
| Broader architecture options | Explicit no LangGraph and no model training | Owner decision carried from Stage 05–06 |

**Tests added:** GSK-19 goal-directed branch selection; GSK-20 contradictory directional claims; GSK-21 selective battle learning; GSK-22 source-limited player resource reads.

**Unchanged:** three-module base architecture and Runner; numeric map ID/X/Y allowed; no hidden map/collision/quest flags or unseen enemy roster; Agent owns semantic places and task/memory; Controller only executes bounded input; strategic battle capability stays modular and model-pluggable.

**Not claimed:** No emulator, reader, model, or gameplay validation was executed as part of this document revision.
