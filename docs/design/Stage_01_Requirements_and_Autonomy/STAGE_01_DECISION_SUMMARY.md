# Stage 01 — Decision Summary (Owner Review)

**Status:** Proposal for approval, 2026-11-03. **Scope:** What the Pokémon Blue agent must do, what counts as autonomous, and which capabilities must arrive when. This stage deliberately does not pick APIs, model providers or timing parameters.

## Core decisions

1. **The target is an autonomous *decision-maker*, not an efficient macro.** An agent may call deterministic routines for routine movement/dialogue, but must choose goals, observe results, adapt to interruptions and abandon failed plans when needed. A fixed starter script remains useful as a test, not an autonomy proof.
2. **Evaluate two things separately: outcome and autonomy.** Obtaining a starter, defeating Brock, and defeating the Champion are the three outcome levels. Each reported attempt must state whether it began fresh or at a checkpoint, whether human help occurred, and what information was available to the agent.
3. **Use playable-new-game for the early baseline.** Skipping title/character setup before an evaluation is acceptable if labeled; it doesn't demonstrate that the agent navigated those screens. A checkpoint run proves the skill from that state, not full-game independence.
4. **Keep the first implementation small.** Starter requires local motion, interactions, dialogue, choice handling and progress verification. Brock adds longer navigation, battles, resource checks, task interruptions and recovery. Full-game field moves, puzzles and broad inventory/party management come later.
5. **General Pokémon knowledge is provisionally allowed.** An agent need not rediscover type matchups or the concept of healing. We propose no prewritten exact route/button script and no live walkthrough lookup in the main baseline. Guided runs may be a separately labeled comparison.
6. **Do not decide pixels versus read-only structured state prematurely.** Compare screenshot-only against a limited hybrid observation feed in Stage 03. Hybrid may be simpler and cheaper, but must be disclosed; broad hidden-event or RNG introspection should not quietly drive the agent. **Owner approval is required before finalizing this policy.**
7. **Every action must report what happened, not merely that buttons were sent.** Historic failures around turning, downstairs transitions, Mom's dialogue and Oak's mixed cutscene are required regression scenarios, alongside random battle interruptions and save/restore coherence.

## What counts as success?

| Milestone | Proof required | Not enough |
|---|---|---|
| **Starter** | Agent navigates starting sequence, chooses a starter, and confirms a Pokémon was received; decisions/actions are logged | A fixed list of A/Down/Right presses succeeds once |
| **Brock** | Agent reaches Pewter, wins Brock battle and confirms Boulder Badge without undeclared gameplay help | Executing the winning battle from a pre-built save and claiming full-game autonomy |
| **Champion** | Complete declared progression and verified Champion victory across a coherent gameplay history | A cheat/warp, assisted finish, or unreported checkpoint retries |

## Three open choices worth your attention

- **Observation tier:** Pixels only vs restricted hybrid vs map/coordinate instrumentation. I recommend researching performance first; this materially changes the project's claim.
- **Knowledge tier:** Default recommendation is general gameplay knowledge, with specific guides or maps allowed only in distinctly labeled experiments.
- **Evaluation starting point:** Recommend a playable-new-game start for early milestones; title/intro autonomy can be added later if valuable.

## Engineering effect

Stage 01 creates stable `REQ-F01`–`REQ-F24` (functional) and `REQ-N01`–`REQ-N12` (operational) requirements. Stages 02–07 must trace their designs to these IDs and propose amendments when evidence contradicts an inherited requirement rather than silently ignoring it.

**Recommended review result:** Approve Stage 01 with the observation-policy decision explicitly deferred to Stage 03. Next: **Stage 02 — Runtime & Tools**, which must verify PyBoy integration and checkpoint/manual-control behavior without trying to solve agent reasoning yet.
