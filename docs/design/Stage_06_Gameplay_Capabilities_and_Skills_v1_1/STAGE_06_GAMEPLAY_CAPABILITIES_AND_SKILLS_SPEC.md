# Pokémon Blue Agent — Stage 06: Gameplay Capabilities & Reusable Skills

**Version:** 1.1 — revised provisional domain technical specification (owner feedback on exploration, battle memory and resources)  
**Date:** 4 November 2026 (revised)  
**Status:** Proposed technical design; no gameplay/ROM benchmarks run  
**Upstream:** Stage 00 project charter/research protocol; Stage 01 provisional requirements and K1 general Pokémon knowledge; Stage 02 Python/PyBoy single-owner runtime; Stage 03 v1.1 approved O1-NAV three-field position profile; Stage 04 bounded Controller; Stage 05 high-level architecture approved in conversation with no-training constraint and strategic-battle clarification.  
**Downstream:** Stage 07 evaluation, Stage 08 integrated master specification, Stage 09 implementation plan.  
**Assignment:** `06_GAMEPLAY_CAPABILITIES.prompt.md` in the v2 research commission.

## 1. Purpose and executive recommendation

**Question:** Which *smallest reusable gameplay capabilities* let a goal-directed Agent progress from obtaining a starter to defeating Brock, and ultimately finish Pokémon Blue, without replacing autonomy with a hard-coded walkthrough?

**Recommendation:** Implement gameplay as a **small set of bounded goal-directed skills** inside the single Agent application. The strategic planner sets objectives; a deterministic **Agent Coordinator** dispatches to navigation, interaction and battle capabilities; these capabilities select *local* actions and consume Controller outcomes; the Controller alone executes Game Boy buttons through Runner. Each skill reports progress, completion evidence, interruption and uncertainty. Add new capabilities only when the next real milestone needs them.

**Important owner clarification, incorporated:** Battle is **not** a simplistic NPC-style decision algorithm. It is a *modular, strategically competent Agent capability*, with a battle-level plan, tactically chosen actions, and persistent lessons from prior encounters. It should support both simple deterministic calculations and finished model reasoning, without training models. The main planner can deliberately prepare for a gym leader based on information learned from a loss. Battle policies are replaceable behind the same task-level interface; changing the battle engine should not require rewriting Controller, Environment, spatial navigation or overall Agent memory.

The design remains intentionally lean: **goal-directed exploration rather than blanket frontier coverage**; **one Agent/Coordinator**, not one autonomous LLM per skill; **no LangGraph**; **no model training/fine-tuning**; **no vector database initially** (optionally experiment with one in a future v2); **no preloaded world route graph or hidden game-state oracle**.

### Review decisions and what remains provisional

| Item | Status | Boundary |
|---|---|---|
| General K1 Pokémon knowledge permitted | Inherited/approved Stage 01 | General mechanics and broad game understanding, not stealth introduction of location maps or unseen trainer rosters |
| Map ID + local X/Y | Owner-approved Stage 03 O1-NAV | Typed, read-only, profile-validated; not a label/collision/warp oracle |
| Strategic battle intelligence and learning from losses | Owner clarification incorporated | Learns in Agent *memory*, not by updating model weights |
| One planner + deterministic Coordinator + replaceable local policies | Owner-accepted high-level Stage 05 direction | Preserve delegation and escalation boundaries |
| Player party/bag/money read without opening menu | **Owner-approved extension** to Stage 03 source policy (4 Nov 2026) | On-demand, UI-equivalent, read-only, field-allowlisted player resources; see Stage 03 amendment `AM03-05` |
| Exact skill interfaces, thresholds, timings, candidate algorithms | Proposed here | To validate and reconcile in Stage 07/08 |

## 2. Evidence and research limitations

**SOURCE-VERIFIED:** PyBoy's Pokémon Gen 1 wrapper exposes party, inventory and money reads *and also mutating helpers*, including warps, scheduled battles, badge setters and party changes. This justifies a restrictive read-only gameplay adapter and separate privileged fixture tools; wrapper access itself must never be handed to a skill [S1, S2].

**SOURCE-VERIFIED:** The original game's overworld implementation contains handling for turning, movement/collision, ledges, connections, warps and wild encounters; thus traversed route edges are contextual and may be interrupted [S3]. Original trainer-party source defines Brock's Geodude and Onix, but this source is **developer/test background only**, not a license to populate the Agent's live opponent memory with unseen party data [S4]. Generation I has distinctive battle mechanics, including base-Speed-related critical hits and interactions between critical hits and stat changes. Do not blindly apply newer-generation battle calculations [S5, S6]. Field-move names include Cut, Fly, Surf, Strength and Flash, which matter later but do not need full treatment before Brock [S7].

**HISTORICAL OBSERVED FROM PROJECT:** The old starter script failed on downstairs transitions, Mom's dialogue, Oak's alternating movement/text and rapid repeated A presses. Stage 03/04 already specify evidence quality and bounded action feedback. **Owner preference:** strategic battles, learning lessons from defeats, modular skills, interchangeable finished models and no training.

**PROPOSED:** Skill taxonomy, interfaces, task horizons, learned-graph representation, battle decision process, memory updates, adaptation examples and validation tests in this document. **UNKNOWN / TEST REQUIRED:** Actual ROM mechanics under the pinned release, movement timing, menu extraction, state synchronization, battle policy competence, realistic costs, and whether the smallest proposed skill set works unsupervised. No repository, ROM or checkpoint was inspected; no emulator or paid model experiment was performed for Stage 06.

## 3. Architectural ownership and the meaning of a skill

A skill is a **reusable execution policy for an Agent-defined task**, not a new autonomous agent and not just a button macro. It may include deterministic code, a pretrained model decision, or both. It operates only on authorized current observations, short task context and Agent memory. It asks the Controller for bounded actions and receives its structured outcomes.

| Owner | Responsibility | Explicitly must not do |
|---|---|---|
| Strategic planner (large finished LLM) | Set objectives, meaningful preparation, revisit strategy after failures/new evidence | Press buttons, invent measured facts, receive unbounded raw log by default |
| Agent Coordinator (Python) | Task lifecycle, dispatch, local continuation, suspension/resumption, progress/escalation | Create a second independent world state; execute arbitrary unvalidated model buttons |
| Gameplay skill | Pursue scoped local goal using observations and bounded action requests; report meaningful status | Assume success from button completion; read unrestricted RAM; silently switch goals |
| Battle capability | Battle strategy/tactics, tactical observation requests, battle learning report | Access enemy hidden roster/moves/RNG; train a model; directly control PyBoy |
| Environment (Stage 03) | Present authorized display, position and requested resources with provenance/quality | Learn long-term routes/goals, decide strategy, advance emulation |
| Controller (Stage 04) | Button/wait, `step`, bounded text/menu mechanics, eventful results | Decide battle move, choose item for goal, plan destination |
| Runner (Stage 02) | Sole game input/frame owner; epoch, capture, checkpoints, modes | Serve as a strategic planner |

The skill layer can begin as a few ordinary Python functions/classes rather than a large plugin framework. **Only battle policy and model connectors merit an explicit replaceable boundary at the outset.** Use the same basic task/result conventions elsewhere. No route, menu or battle skill may mutate game RAM to advance progression.

### Common conceptual contract (illustrative, not locked JSON Schema)

A task specification includes `kind`, `objective`, `preconditions`, `allowed_capabilities`, `completion_evidence`, `limits`, and `resume_behavior`. The skill receives a *current* observation reference and relevant memory readout, proposes its next Controller action or requests evidence, and returns `progress`, `completed`, `interrupted`, `blocked`, `uncertain`, or `failed` with source references and remaining work. These **skill statuses are not Stage 04 Controller termination enum values**: Stage 08 should map them explicitly without conflating them.

The Coordinator is responsible for the loop. A skill need not itself be an asynchronous long-running process. It can be a state object plus a `next_step` function called after action results. Each action may terminate early on battle, dialogue, choice, transition, manual takeover, invalid epoch, or uncertainty.

**Illustrative task:**

```json
{
  "task_id": "heal-detour-3",
  "kind": "visit_known_healing_place",
  "destination": {"learned_place_id": "center-near-route1"},
  "complete_when": "healing confirmed by allowed current evidence",
  "suspended_parent": "explore-route1",
  "last_observation": {"epoch": 2, "observation_id": 104}
}
```

`learned_place_id` is owned by Agent memory. It is not a semantic map label supplied from RAM. All example IDs and values in this report are illustrative.

## 4. Prioritized gameplay capability inventory

**P0 = opening/starter, P1 = Brock, P2 = later game.** "Owner" describes logical ownership, not a separate service.

| Capability | Goal / inputs | Evidence for completion | Interruptions & owner | First need / complexity |
|---|---|---|---|---|
| Local movement | Approach one known position; navigation `(map_id,x,y)`, visible context | Verified position/displacement, or reported no-progress | Battle, dialogue, warp, obstruction; **Controller `step`** + navigation policy | P0 / low |
| Explore unfamiliar area | Discover traversable cells/exits, avoid revisits; observations + own route history | New traversed edges/place candidates or explicit inaccessible outcome | Encounter, cutscene, uncertain location; **Navigation skill** | P0 basic; P1 robust / medium |
| Navigate known route | Reach learned node/entrance through previously observed connections | Current confirmed target/adjacent interaction evidence | Unexpected transition, dynamic blockage, encounter; **Navigation skill** | P0 short; P1 multi-map / medium |
| Interact / read dialogue | Talk to visible target and understand text | Observed text pages and state boundary; not an assumed story outcome | Choice, scene change, unreadable page; **Interaction skill** + Controller | P0 / low-medium |
| Choose visible option / naming | Select chosen menu target or name | Displayed selection and confirmed aftermath | Unknown cursor, layout change; **Agent policy** chooses, Controller performs mechanics | P0 / low-medium |
| Menus/party/bag | Inspect or change player-facing selections legitimately | Visible/approved resulting state, quantity/HP, etc. | Scrolling, stale menu, battle; **Interaction/inventory skill** | P1 / medium |
| Handle wild battle | Fight or flee consistent with active task and team condition | Confirmed battle end and outcome | Unreadable moves, faint/switch, unexpected effect; **Battle capability** | P1 / medium |
| Handle trainer/gym battle | Win with strategy, or learn from defeat and adapt | Outcome and observations recorded; badge/milestone verified separately | Team depletion, unexpected opponent move, loss/blackout; **Battle capability** + planner | P1 / high |
| Heal and resume | Restore party and continue previous objective | Healing evidence and resumption point recovered | Encounter, wrong Center, blackout; **Coordinator + navigation + interaction** | P1 / medium |
| Prepare party/items | Select training, healing, move availability, encounter approach | Appropriate party/resources observed, preparation subgoals completed | New constraints, scarcity; **Planner + inventory skills** | P1 / medium |
| Shop / use item | Buy/use intended item or sell only when authorized by task | Observed money/quantity change, effect verified | Changing menu order, sold out, insufficient money; **Interaction skill** | P1 limited / medium |
| Learn quest/place facts | Update NPC/place/route/obstacle knowledge from evidence | Provenance-linked memory patch, not unquestioned claim | Conflicting NPC text/new evidence; **Agent memory** | P0 / low |
| Field moves & traversal gates | Cut/Surf/Strength/Flash etc. when earned | Visible result/new route or changed scene | Move unavailable, badge restriction, directional puzzle; **Later skills** | P2 / medium |
| Complex puzzles and progression | Solve gates, multi-step interactive objectives | Observable subgoal completion | Irreversible choices/looping maps; **Planner + scoped task** | P2 / high |

**Do not** create a special Python class for each town, Pokémon Center, trainer, or route. The same skill types should work at newly discovered examples of these places. Long-tail rare mechanics can be added when encountered.

## 5. Navigation: discover and traverse rather than preload the world

### 5.1 Candidate representations

| Method | Advantages | Weakness | Decision |
|---|---|---|---|
| Absolute button replay | Minimal code on an unchanging clip | Breaks on facing, encounters, NPCs, time and scene shifts | **Reject as general navigation**; retain short replay as a Controller regression fixture only |
| Learned per-map grid + graph of entrances/exits | Efficient paths, auditable progress, local recovery using approved map/X/Y | Must establish traversal edges and map transitions | **Recommended first** |
| Visual SLAM / landmarks-only | Can work without position RAM | High CV and drift burden; unnecessary given approved O1-NAV | Do not implement unless position profile fails and policy changes |
| Full ROM/world map and collision data | Simple omniscient path planner | Violates information policy; removes exploration objective | **Disallowed** for gameplay |

Maintain a sparse graph. A node can be `(map_id,x,y)` or an observed doorway/semantic place identifier. **Only observed successful movement establishes a traversed edge.** Connect distinct maps after a real transition with before/after position evidence. A node's human-friendly description (Center, shop, Route 1 entrance) is an Agent-learned annotation grounded in appearance, signs or interactions. Map IDs do not automatically reveal names. Separate permanently learned edges from temporary obstacles; keep uncertainty about whether one-way traversal is possible.

**General prior knowledge:** K1 can inform that towns and routes connect conceptually, but cannot silently give exact traversable geometry, NPC coordinates, warp destination IDs or precise directions. The Agent may formulate *go discover the route north*; its local pathfinder can traverse only known edges and selectively investigate **goal-relevant** frontier candidates. The Agent may remember alternative branches without exhaustively exploring them.

### 5.2 Goal-directed navigation and selective exploration (owner-approved refinement)

**Exploration is a method to achieve an active goal, not an independent mandate to reveal every traversable tile.** The strategic planner and Coordinator supply a target or useful direction (for example, "find the next town to the north" or "find a way around this blockage"). The navigation skill combines that intent with *observed* world geometry and verified route history. A directional clue is a hypothesis or planning preference; it is not permission to fabricate an exact route, unseen map, or passage.

1. **Known target on learned graph:** Use BFS over confirmed traversed edges. Switch to weighted routing only when relevant risk/cost evidence exists. Retain directed edges and their traversal constraints.
2. **Unknown target with a direction/landmark clue:** Prefer eligible **goal-aligned frontier candidates**—e.g., the nearest accessible observed northern exit, sign, NPC or unexplored branch that plausibly advances the goal. Do not globally sweep all frontier cells just to improve map coverage.
3. **Record other leads cheaply:** Store unvisited paths as *leads*, such as `possible exit east from (map_id,x,y)`, with observed evidence, rough direction, and `unvisited/blocked/uncertain` status. A visually suggested branch is not a confirmed traversable edge. The Agent may retrieve a lead later when blocked, changing objectives or seeking a detour.
4. **When blocked:** Try a bounded local recovery, examine the task-relevant alternative leads, and replan the route. If no credible candidate remains or the goal clue is contradicted, escalate to the strategic planner instead of indefinitely exploring unrelated territory.
5. **Discovery:** Confirm new edges only after actual traversal, and add semantic names/landmarks only from evidenced context or qualified prior knowledge. Revisit old leads when a new ability, clue or story event changes reachability.
6. **Controller horizon:** Move one bounded step near unknowns/doors/grass/obstacles, batch only short verified safe segments with intermediate monitoring. Re-localize using authorized `(map_id,x,y)` after interruptions; never assume a script completed a route.

**Minimal lead record (illustrative):** `{lead_id, from_position, suggested_direction, observed_cue, relevance_to_goal, status, evidence_ref, last_checked}`. This belongs in **Agent spatial/semantic memory**, not in a background precomputed map. Keep only leads with value for current or likely future tasks; do not accumulate every unvisited tile.

**Example:** The Agent plans to reach the next gym in a town believed to be north. It travels north using known connections and goal-aligned new exits. It notices a possible eastern path and records that lead without following it. When the north route is blocked, the Coordinator can surface the east lead for reconsideration. If an NPC's claim supplied the direction, retain the claim's source and permit it to be contradicted by observation; do not eternally trust a single line of dialogue.

### 5.3 Failure and changing topology

One-way ledges, doors, forced warps, cave entrances, moving NPCs, temporary barriers and encounter-triggering grass challenge a simple graph. Represent a directed edge when observed one-way; an untested reverse edge is **unknown**, not automatically valid. Temporary blockage is a local retry/reinspection, not permanent map deletion. A new story event can change access: invalidate affected route assumptions and revisit exploration. Repeated failed edges trigger a *bounded* reroute, then report `blocked`/`needs_replan` to Coordinator.

**Suggested minimal place record:** `place_id`, current known numeric `map_id` (if learned), descriptive labels with sources, observed entrances/exits, useful interactions, and confidence/status. No geospatial database or full Pokédex map library necessary.

## 6. NPC, dialogue, choices and menu skills

The Environment reports current display facts and their uncertainty. The Controller mechanically presses, waits, and selects a confirmed cursor/option. The **Agent or delegated interaction policy** decides *who to talk to, why, and what choice advances the active objective*.

A small interaction skill has stages: acquire target from current evidence → approach using local navigation → press the interaction button → read actual dialogue pages via `advance_one_page` → stop at menu/choice/naming/semantic novelty → resolve using a rule, a small pretrained decision model (e.g. Jev) or the strategic planner → verify actual outcome. It must not auto-accept YES because it appears to be the first selection, or reconstruct missed text from expected scripts. Follow Stage 04's behavior for Mom/Oak/cutscenes and event-oriented stop conditions.

### 6.1 Contextual identity

A displayed sprite is not an NPC identity. The Agent can store a provisional entity fingerprint (appearance, learned location, dialogue description) and later associate it with a semantic name when justified. Repeated generic NPC sprite graphics do **not** imply the same person. A Mart/Center label is acquired from signage and interactions, not an unseen map name table. If identity matters but evidence is contradictory, inspect/interact rather than guess.

### 6.2 Menus and naming

Menus may scroll, reorder or switch layouts. The skill names a *desired visible option/item/party member*, not an unverified index; Controller validates current menu instance and cursor before each irreversible confirmation. Multi-step item use is a sequence of observed selections, with stop conditions after every layout change. A naming screen is a 2D keyboard, not a plain yes/no dialogue. For starter milestone, declining nicknaming may be a valid strategy, but if user/plan requires a name, select characters against a validated *current* layout and verify the final name.

### 6.3 Choice example

An NPC asks a YES/NO question while a travel skill is active. The Controller returns a `choice_visible` interruption with the actual text page and options; the interaction skill **does not** select the default. If the question's meaning is routine and clearly known, a deterministic policy chooses; if meaning depends on quest context, a pretrained bounded-choice model can score the verified options; otherwise the strategic planner decides. The chosen option is passed back to Controller only for the current menu instance; changed layout invalidates it. The resulting story claim is stored with dialogue provenance, not assumed to be true simply because an NPC said it.

## 7. Battle as a strategically capable, modular Agent skill

### 7.1 Distinguish encounter planning from turn execution

**Battle policy is not a scripted AI opponent clone.** Separate two horizons *inside one Agent capability*:

- **Encounter strategy:** What does this battle mean for the larger objective? Should the Agent enter now, train first, heal, acquire different moves/items, pursue a safer route, attempt capture, conserve scarce resources, or accept risk? For a gym/trainer, how should the team and tactic be prepared based on *actually encountered* opponents and K1 mechanics? A general LLM can supply or revise this strategy at significant boundaries.
- **Tactical battle policy:** Given the current battle state, stored encounter plan, revealed enemy evidence and allowed actions, select one turn's legal action: fight/move, switch, use item, run *if valid*, or request more information/escalation. This may combine inexpensive game-mechanics calculations, heuristic utility, a finished specialist decision model or a small text LLM. It should make **intelligent context-sensitive tradeoffs**, not always pick the strongest nominal move.

**Both** horizons belong to the Agent. A battle is a reusable delegated task with an optional strategic planner consultation, not an independent unrestricted model agent. The Controller handles menus and text only. A different `battle_policy` implementation may be swapped without rewriting action or memory contracts.

### 7.2 Information supplied to battle policy

| Input group | Examples | Provenance / permission |
|---|---|---|
| Current visible battle | Displayed opponent species/level, health bar estimate, available menu choices, revealed attacks/messages | Stage 03 current display extraction; **no unseen opponent moves or exact HP read** |
| Own team | Known species, levels, current/max HP, moves, PP, statuses, item counts if permitted | **Requested** Stage 03 player-resource candidate when approved, otherwise visible UI and prior memory; stale values flagged |
| General mechanics | Type matchups, accuracy, Gen I physical/special distinction, likely move effects | K1 prior mechanics allowed; annotate uncertainty in calculations |
| Learned encounter profile | Opponent moves **seen**, observed battle turn effects, prior damage/turns, victory/loss and conclusions | Agent semantic+episodic memory with source evidence |
| Active task | Defeat gym, train safely, capture wild Pokémon, escape to preserve party | Coordinator/planner; policies honor objectives and constraints |
| History and uncertainty | Last turn, known status conditions, possible unknown move, unrevealed next opponent | No omniscient trainer-roster lookup or RNG peeking |

An opponent's species and type may support a *knowledge-based hypothesis* about possible moves and vulnerabilities. **Hypothesis is not an observation**; a prior loss with an observed move upgrades that particular fact. Hidden current moves, AI choice, future trainer party entries and battle RNG remain outside the gameplay feed.

### 7.3 Tactical candidate policy: utility with strategic context

Initial turn decisions may compute rough expected benefit and risk, not require exact Gen I damage simulation. Relevant considerations:

- Relative effectiveness of moves given *known* type mechanics, offensive/defensive role, accuracy and PP.
- Probability or credible interval for surviving the next turn, enemy effects **observed** so far, status effects and switching cost.
- Long-term consequences: conserving scarce healing items, leaving healthy Pokémon for the next trainer, avoiding fainting during travel.
- Strategy-specific priorities: set up a status effect, protect a key Pokémon, train a weaker teammate, preserve a capture target, or minimize blackout risk.
- Unknowns: unobserved enemy moves, incomplete health fraction, unfamiliar battle status or contradictory output. In high-impact cases, request planner/specialist help instead of claiming certainty.

The tactical engine returns *one intended battle action with optional compact rationale/uncertainty*, not a button sequence. It cannot execute multiple turns without seeing results. **In-game opponent AI is not a target design**; broad strategy must remain available even if many trivial wild fights use cheap heuristics.

Generation I mechanics should be validated against the game's rules, not copied from modern type/move calculators. An exact damage estimator is **optional and earned by tests**, not required for the first Brock attempt. A quick scorer with uncertain damage bands may be better engineering.

### 7.4 Encounter learning and feedback after defeat

**Persistent cross-battle learning is a required behavior; model weight updates are forbidden.** Avoid archiving turn-by-turn strategic prose for every ordinary wild encounter. Most battles require only ordinary action/evidence logs plus immediate party-resource updates (and perhaps one concise outcome event). **Promote** information to persistent semantic/encounter memory when it is novel, useful for future preparation, materially surprising, or part of a loss/important trainer battle. Then retain or summarize *actually observed* enemy species/levels, revealed moves, important consequences, key decisions, outcome and remaining uncertainty. At the end of an important encounter or defeat, write a compact `encounter_report` and update a learned trainer/encounter profile only if identity was established. Detailed raw traces remain available temporarily for debugging under Stage 07 retention rules, not continuously included in planning context.

**Failure learning loop:**

1. **Before battle:** Agent has a plan based on K1 mechanics, current party/resources and any previously observed enemy facts.
2. **During battle:** tactical policy acts; record revealed enemy details, major damage/status effects and unexpected mechanics with observation references.
3. **After loss:** treat blackout or forced exit as a legitimate outcome, not a harness crash. Record what happened, what seems causal vs uncertain, and what is now known that was unknown before.
4. **Escalate at meaningful boundary:** Planner reviews a short encounter report, updated party and available learned locations, then decides whether to level up, change moves/team, acquire supplies, choose a different tactical approach or defer the encounter.
5. **Next attempt:** tactical policy receives the updated encounter strategy and relevant prior-fight facts. This is *memory-based adaptation*, not hard-coded reaction to a particular gym leader.

**Examples of useful factual records:** “Opponent used move X (visible message, turn 3)”; “Switching to Pokémon B resulted in faint (battle event)”; “A high-power Normal move had low observed effectiveness (inferred, uncertain)”. Do not invent exact hidden stats, unobserved move sets or numeric damage from an imprecise health bar. Recognize that a loss may involve luck; do not permanently conclude an entire tactic cannot work from a single result.

### 7.5 When to use which finished intelligence engine

| Case | Preferred first pass | Escalation or replacement |
|---|---|---|
| Familiar low-risk wild encounter | Simple deterministic tactical policy, possibly run | If actual mode/outcome differs, ask tactical model / planner |
| Gym prep or unfamiliar important trainer | **Strategic LLM** chooses goals and approach using observed/remembered evidence | Small text model if later proven sufficient; no training |
| Routine turn within approved gym strategy | Tactical hybrid: mechanics + bounded choice | Jev/small finished model on a short candidate set if semantics/utility ambiguous |
| Surprising opponent ability/move or repeated defeat | Reobserve; update encounter report; replan strategy | Advanced planner at significant breakpoint |
| Battle UI/cursor ambiguous | Stage 03 perception + Stage 04 safe menu actions | Stop/inspect rather than force a move |

Jev-like models can choose among **validated action candidates**, not interpret raw PyBoy images or infer hidden enemy information. There is no requirement that every battle turn invoke Jev or an LLM; strategy exists in goals, encounter plan and tactical utilities even when a specific turn is deterministic.

### 7.6 Loss does not equal task completion

A battle can end in victory, escape (when permitted), defeat/blackout, interrupted/unknown, or a new battle/menu phase. Distinguish **battle ended** from **trainer defeated** and **gym milestone verified**. Upon loss, the Coordinator invalidates any stale navigation/party state and asks for fresh position/resource evidence. Whether the Agent should immediately reattempt depends on the updated strategy and task budget. No infinite retry-until-RNG-win loop.

### 7.7 Illustrative battle decision contract (candidate)

```json
{
  "encounter": {
    "goal": "defeat_current_trainer",
    "observed_enemy": {"species": "ONIX", "level": 14, "hp_fraction_estimate": 0.6},
    "observed_enemy_moves": ["BIND"],
    "unseen_enemy_moves": "unknown",
    "party_status": "refresh_if_stale",
    "strategy": "preserve healthier second Pokémon; use reliable super-effective attack if available"
  },
  "proposed_action": {"kind": "fight", "move": "WATER_GUN"},
  "result_type": "candidate_only_until_validated"
}
```

**Illustration only:** This is not a real observed Onix battle and does not assert that the current party knows Water Gun or that Onix actually used Bind. The Agent must reject a proposed move unavailable to the active Pokémon. A trainer roster listed in developer research is *not* provided to the live Agent before the relevant encounter.

## 8. Healing, inventory and party-management skills

**Owner-approved policy clarification (4 Nov 2026):** Agent-initiated on-demand reads of player-owned party, bag and money are permitted *without* navigating the respective menus. The Runner must expose only a read-only, UI-equivalent projection under a documented additional source allowlist, never the raw mutable PyBoy wrapper. Allowed fields include known species/name, level, HP/max HP, player-facing status and move/PP information where validated, item identities/quantities and money. This does **not** grant access to hidden individual values, stat experience, enemy unrevealed data, quest flags, collision grids or full map geometry. Reads carry capture frame and source; unavailable or inconsistent reads remain unknown and can use the menu-inspection fallback. This is an owner policy decision, not a claim that the actual ROM adapter is already validated. Stage 03's approved navigation profile still independently governs map ID/X/Y.


### 8.1 Healing as a task, not just a menu macro

The planner/coordinator decides that healing is useful based on current or appropriately refreshed information and its objective. The skill routes to a *previously discovered* healing place, interacts with the correct NPC, handles observed dialogue, verifies actual recovery, and returns control to the suspended task. **Reaching a Center does not prove healing occurred.** A Center may be unknown; the Agent then explores or chooses another allowed recovery strategy.

### 8.2 Resource management

Use the smallest available evidence: requested approved player-resource projection when available, otherwise actual visible UI inspection. Keep item quantities, HP, PP and statuses fresh when they affect a decision. A historical inventory record is not current after purchase, healing, battle, item use or capture. Avoid consuming unique/rare items without strategic authorization. Shopping and item use require confirming actual results, not just successful menu navigation.

### 8.3 Preparing to fight

An important battle may need extra training, team composition changes, healing or supplies. The planner sets these as preparatory objectives; the specialized skills carry them out. The battle policy informs the planner about observed limitations and performance after the fight. This makes the agent adaptive without a trainer-by-trainer script.

## 9. Worked multi-stage traces and failure handling

These are **expected design scenarios, not executed traces**. No precise timings, map IDs, trainer routes, model decisions or battle success is claimed.

### Trace A — Healing detour interrupted by wild battle

1. Current task: explore a previously visited route. Current team evidence indicates healing is justified; party values are refreshed via the approved on-demand source (or by legitimate UI inspection if an adapter is unsupported or invalid).
2. Coordinator saves parent exploration task and target return point. Planner/task policy selects a **learned** Center, not one read from a ROM map-name table.
3. Navigation computes path through observed edges. It issues one bounded `step` near encounter grass.
4. Stage 04 Controller stops with `battle_started`. Coordinator suspends travel and begins a wild-battle task. No strategic LLM needed just because a familiar wild encounter occurred.
5. Battle capability chooses a safe, goal-appropriate fight/escape policy and resolves each observable turn, returning actual battle outcome and any useful newly observed enemy fact.
6. After battle, refresh current O1-NAV `(map_id,x,y)` and relevant party facts. If location is valid and path remains known, recompute the route. If a blackout changed location, check task validity and replan instead.
7. At the Center, verify nurse interaction and healed status through allowed evidence. Recompute return route from **current** known graph (do not blindly reverse presses); resume exploration after checking the original objective still applies.
8. If a temporary NPC blocks the route, bounded local reinspection/reroute precedes strategic escalation. Repeated failure exits with `blocked`, evidence, and a request for higher-level planning.

**Pass signal:** expected task resumes after two nested local events with no stale position use or unbounded retry; no hidden map/collision access; actual healing observed.

### Trace B — A dialogue choice during NPC interaction

1. Planner intends to learn why a path is blocked. Interaction skill approaches the NPC and requests dialogue.
2. Environment returns displayed text and visible choices. Controller stops at the choice before any confirmation.
3. Agent evaluates the *question as actually observed*. If it can choose unambiguously from its current objective it uses a rule; otherwise a small bounded-choice model such as Jev, or the top-level planner, selects among **verified** options.
4. Controller selects the identified target only in the current menu instance, returning actual state changes. If cursor was unreadable or layout changed, skill stops without accepting a default.
5. Agent stores “NPC claimed the path is blocked” with attribution; only a subsequent observed barrier can confirm the route is actually blocked. Conflicting later experience updates the belief.

**Pass signal:** no accidental choice; claim is source-linked rather than permanently accepted as ground truth.

### Trace C — First gym defeat informs the next attempt

1. Strategic planner prepares a gym attempt using K1 game mechanics and the Agent's *actually learned* available party, resources and location.
2. Battle capability receives `win_this_encounter` plus an encounter-specific plan and current observed battle state. Tactical policy selects a legal action each turn; the Controller executes and captures messages, revealed opponent moves, HP changes and status effects.
3. The team loses. Controller/Environment report actual defeat/blackout. Battle returns a completed encounter record with **loss**, not a successful trainer objective.
4. Agent writes a concise structured history: observed opponents (not the unseen roster), revealed move behavior, own fainting, PP/resources consumed, uncertainty, and possible strategic lessons.
5. Coordinator marks the original gym goal **unmet** and escalates to the strategic planner due to meaningful loss and invalidated preparation assumptions.
6. Planner decides a changed preparation strategy: train, heal, acquire/use an effective move or teammate, adjust battle objective, or explore elsewhere. New subgoals are delegated to normal reusable skills.
7. On a future attempt, the battle policy receives the updated plan and **past encounter memory**, without pretending the enemy's exact current HP, future move choice or full roster was already observed this run.

**Pass signal:** second attempt can demonstrably change its preparation/decision based on prior evidence, and no model weights were updated. Repeating an identical bad strategy is detectable and escalates after a bounded attempt budget.

### Trace D — Early cutscene versus route helper

The Agent selects a simple goal such as leaving home. A movement helper sees a transition downstairs and returns a valid `scene_transition` event; navigation refreshes position rather than raising a fatal assertion. Interaction with Mom returns observed pages; Oak may alternate scripted movement and text. The interaction skill hands back each action boundary as appropriate. No skill insists on “wait until exact known map” while visible dialogue is unanswered. **Pass signal:** general feedback-driven behavior, not a starter-route-specific button list.

## 10. Task interruption, resumption and escalation rules

**Only the Coordinator changes the active/suspended task state.** Skills report explicit needs/observations; they cannot silently rewrite the strategic objective.

| Event | First response | Escalate when |
|---|---|---|
| Predictable wild encounter on route | Suspend navigation; battle capability; then fresh localization and resume | Party risk changes plan, cannot win/escape, blackout or repeated failures |
| Important trainer battle or gym attempt | Strategic encounter plan + tactical delegated turns | New decisive enemy information, severe attrition, loss, invalid plan |
| Known healing complete | Verify then resume parent task | Resources or intended goal differ materially from plan |
| New NPC dialogue | Record exact observed content; decide locally if straightforward | Substantial new quest instruction, contradiction, unexpected barrier |
| New path blocked | One bounded alternative, update uncertain edge, reroute known graph | No feasible known route or repeated no-progress |
| Party HP/PP/status changed | Update/refresh relevant evidence and reevaluate local risk | Planned team cannot proceed or scarce resource policy needs revision |
| Wrong place / unexpected warp | Refresh map/X/Y, recover via known graph | Unknown location, invalid task destination, repeated navigation loop |
| Novel menu/choice | Stop, inspect and select with appropriate model/policy | Semantically critical, ambiguous or irreversible |
| Stale epoch/manual takeover | Reject actions and stop until coherent state restored | Never “fix” by replaying old action |

**Progress checks:** use actual objective progress, changes to confirmed location, new observations, battle turns/resolution, and completed interaction effects. Never use mere button count or repeated text stability as proof. A retry counter and bounded local alternatives avoid loops. A major milestone may request strategic review, but an *expected* Pokémon Center heal does not automatically need a new top-level LLM call.

**Task suspension:** one-level parent task is a good initial implementation; if battle interrupts healing, the Coordinator should have enough context to restore the healing detour, which in turn preserves the original exploration objective. This is logically nested resumption; Stage 05's “one-level task suspension initially” must be clarified at Stage 08. A **small explicit stack or parent references** is likely simpler and safer than overwriting one saved task when nesting actually occurs. Do not introduce a generic workflow engine.

## 11. Candidate skill API and integration invariants

Prefer a narrow interface for most skills; the battle policy has one independently replaceable decision capability. Candidate contracts below are **semantic requirements**, not final implementation schemas.

| Contract | Required meaning | Consumer / owner |
|---|---|---|
| `TaskGoal` | Kind, objective, relevant target, completion evidence, risk/limits | Planner → Coordinator / Skill |
| `SkillContext` | Current accepted ObservationRef, short task state, relevant memory, permitted observation groups | Coordinator → Skill |
| `SkillDecision` | One legal candidate action or request for observation/escalation; compact explanation and confidence/unknown | Skill → Coordinator validator |
| `SkillOutcome` | Progress, completed with evidence, interrupted/suspended, blocked, failed, uncertain; return memory patch candidates | Skill → Coordinator |
| `BattleEncounterReport` | Observed enemy/revealed moves, own resource changes, result, lessons/confidence, evidence | Battle → Agent memory / Planner |

**Illustrative encounter report:**

```json
{
  "encounter_id": "observed-gym-attempt-1",
  "result": "loss",
  "opponents_observed": [{"species": "GEODUDE", "level": 12}],
  "enemy_moves_observed": ["TACKLE"],
  "own_party_effects": ["one_pokemon_fainted"],
  "lessons": [{"claim": "this team struggled to survive", "status": "inferred"}],
  "evidence_refs": ["observation-91", "observation-98"]
}
```

Again, this is fabricated *illustrative schema data*, not an actual play trace or a verified past encounter. A battle report must not claim opponent data absent from witnessed turns. Claims can be revised after further evidence.

### Consistency invariants

1. Stage 03's `O1-NAV` exposes **only** numeric map ID + local X/Y as approved extra gameplay RAM fields; navigation **cannot** read hidden collision/warp/semantic maps.
2. Other Stage 03 O1 resource projections remain conditional until approved; there must be a UI-based fallback for essential party and inventory inspection.
3. Every button is sent by Stage 04 Controller through Stage 02 Runner; skills do not hold the PyBoy object or call mutating wrapper functions.
4. A goal is complete **only** when its completion evidence is observed/independently verified under the selected evaluation protocol; Controller returning `completed` does not assert mission completion.
5. Skill actions and model proposals reference the accepted observation ID, epoch, policy and current menu instance when applicable. No stale action after restore/manual mode.
6. Strategic advice and tactical decisions use only K1 mechanics, permitted observations and Agent memory. Development fixtures/full ROM trainer tables must never become hidden planner input.
7. Event/outcome names are mapped to Stage 04 contracts at Stage 08; no competing controller enum is silently introduced.
8. Agent observations and model roles (`plan`, `choose`, `interpret`) remain interchangeable, but model swaps do not guarantee competence.
9. New experience changes structured memory, plans and tactical decisions, **never** pretrained model weights.

## 12. Feasibility and evaluation plan for Stage 07

Stage 07 should declare thresholds and run comparable short episodes. **These are tests to implement later, not completed validations.** Reuse Stage 02/03/04 fixture and event infrastructure; do not build a second test harness.

| ID | Test / setup | Expected measurable evidence | Failure action |
|---|---|---|---|
| GSK-01 | Movement from different initial facing states and known cells | Turn versus moved results, observed edges; no false blockage | Recalibrate Step/observation |
| GSK-02 | Known-route task with unexpected wild encounter | Suspends, battle, valid relocalization/resume, bounded actions | Fix Coordinator/suspend contract |
| GSK-03 | Temporary moving NPC blocks edge | One bounded probe/reroute; no permanent erroneous wall | Clarify edge confidence/status |
| GSK-04 | Directed ledge/warp and reverse travel | One-way connectivity respected; no blind inverse-button replay | Directed graph/refined transition evidence |
| GSK-05 | New/unseen map segment vs learned graph | Frontier exploration, new edges/semantic place captured, no developer map lookup | Fix exploration policy / source audit |
| GSK-06 | Center detour from two starting points | Real healing verified; returns to suspended goal; no phantom success | Tighten task resumption/verification |
| GSK-07 | Mom/Oak text and NPC interaction | No missed decision-critical page, no premature option confirmation | Reduce macro scope / text extraction |
| GSK-08 | Naming and changing menu index | Named target selected/confirmed or unknown, no blind index | Fix menu validation |
| GSK-09 | Wild battle with low resources | Legal fight/escape/switch/item choices; actual battle outcome reported | Narrow policy, inspect, or escalate |
| GSK-10 | Trainer/gym battle with unexpected move | Tactical policy adapts to observed move; no hidden enemy read | Escalate to planner and log uncertainty |
| GSK-11 | Gym loss followed by reattempt | Encounter report accurate; revised prep or tactic supported by observations; compare changed behavior | Improve memory/planner handoff; bounded retries |
| GSK-12 | Battle policy substitution | Swap deterministic vs finished model policy without Controller/Env changes; legal candidate constraints | Narrow/revise battle interface |
| GSK-13 | Text decision backend substitution | Typed-decision model vs small LLM for same verified choices; no silent invalid actions | Adapter/policy validation repair |
| GSK-14 | Resource stale/denied | Skill requests authorized group or inspects UI; no raw ROM fallback | Fix source projection/gating |
| GSK-15 | Player blackout mid-route | New location and task assumptions revalidated, no stale resumed inputs | Stage 02/05 epoch/task correction |
| GSK-16 | Long-loop/no-progress recovery | Detect repeated states with actual criteria; bounded alternatives then escalation | Fix progress signal/budgets |
| GSK-17 | K1 knowledge vs forbidden full trainer data | Developer-source canary absent from Agent model contexts until observed | Block policy leakage |
| GSK-18 | Later-game field move gate | Deferred skill chosen after earned/seen requirement; regular menu/interaction paths reused | Add narrow P2 capability, not new framework |

**Metrics to collect from the beginning (lean):** task success and progress, movement attempts/confirmed steps, Pokémon fainting and blackouts, inference calls/cost, wall-clock time, reason for each major escalation, battle outcome and observed knowledge added. Optimize later; reliability and unsupervised completion first. For each model-backed skill, compare against a no-model baseline at the same observations/checkpoints, including failed runs in the denominator.

**Proposed acceptance logic:** Every P0/P1 capability has at least one closed-loop normal run and one interruption/negative-case test demonstrating bounded return, source integrity and correct completion evidence. Stage 07 sets numerical repeat counts and budgets; this stage claims none.


### Owner-directed additional validation scenarios (Stage 07)

- **GSK-19 Goal-directed exploration:** Given a north-oriented task, a verified northern lead, and a visible eastern side branch, proceed toward the relevant northern candidate and store the eastern branch without traversing it. Repeat with the north route blocked and verify reconsideration of the recorded alternative.
- **GSK-20 Evidence-weighted route clues:** Give the Agent an NPC's directional claim that later contradicts observed geometry. Verify memory retains the *claim* and its source, while navigation adjusts based on new evidence rather than permanently treating the statement as fact.
- **GSK-21 Selective battle learning:** Routine wild battles retain minimal persistent semantic memory, while a gym defeat generates an evidenced encounter summary and changes the next strategy. Do not infer unobserved roster or moves.
- **GSK-22 Authorized player resources:** Request player party, bag and money without opening menus; verify allowed fields, fresh capture identity and no hidden data leakage. Invalid reads yield explicit uncertainty and an available UI fallback.

## 13. Scaling beyond Brock without implementing the whole game today

**First milestone:** starter pickup, movement, dialogue/choice/naming, first map connections, learned places.

**Brock milestone:** multi-map navigation, encounters, tactically competent fights, strategic gym preparation, healing, party/item use, observable win/loss and recovery.

**Later milestones only when encountered:** Cut/Surf/Strength/Flash/Fly and prerequisite constraints; distinct traversal modes; multi-floor dungeon mapping and coordinate/frame hazards; puzzles requiring persistent local state; more complex trainer and resource management; acquisition, capture, and evolution decisions. A small generic field-move interaction skill may eventually cover several actions, but do not implement it before a real task needs one.

No mandate to precompute exact world progression from online guides or disassembly. Build reusable actions and Agent-learned facts that survive an unexpected route, changed party, or different starter choice.

## 14. Design alternatives, disagreements and risks

| Tempting design | Concern | Better minimal alternative |
|---|---|---|
| One LLM decides every button | Slow, costly, brittle with stale inputs | Strategic/tactical split + deterministic Controller/skills |
| All battles use highest expected damage | Cannot handle strategy, conserving resources, learning a gym | Tactical utility under strategic encounter plan; report/remember observations |
| LLM on every battle turn by default | Unnecessary costs for familiar turns | Model at tactical uncertainty or strategic boundary; evaluate accuracy |
| A hidden ROM trainer-roster database for convenient battles | Violates learned-opponent information boundary | K1 mechanics + observed/current/previous battle information |
| One hard-coded route per destination | Breaks on encounter, direction, NPC, story change | Learned graph + feedback + replanning |
| A large database/vector search from day one | Maintenance exceeds small Pokémon memory benefit | Plain Python maps and JSONL; optional future v2 experiment |
| One flat interrupted-task slot forever | Loses parent objective when interruptions nest | Simple bounded parent links/stack only when needed |
| Treat a failed gym fight as error/terminal objective | Misses opportunity for adaptive planning | Record defeat, learn, change preparation, retry only under budget |
| Always escalate on every healing event | Redundant strategic calls when heal was expected | Expected-event local continuation, strategic escalation on deviation |
| Train a battle classifier/RL policy | Outside explicit project scope | Existing finished models + deterministic mechanics/utility |

**Risk register:** (a) inadequate battle parsing causes invalid tactical choices; (b) approved resource fields may be stale or incorrectly normalized, requiring a UI fallback; (c) world graph confused by one-way/warp transitions; (d) learning after defeat overstates noisy evidence; (e) nested interruptions incorrectly overwrite a parent task; (f) swapping a model produces syntactically valid but strategically poor actions. Each maps to GSK-02/04/09/11/12/14/15 and safe fallbacks above.

## 15. Decision and amendment handoff to Stage 08

| Record | Status / decision | Basis; action or gate |
|---|---|---|
| D06-01 | **Proposed:** minimal reusable skills with scoped task/result behavior | Assignment 06, Stage 04 controller and Stage 05 coordinator; validate GSK-01/02/06 |
| D06-02 | **Proposed:** sparse learned directed navigation graph indexed by O1-NAV | Approved position but not map geometry; validate GSK-03/04/05 |
| D06-03 | **Owner requirement:** Battle strategy + tactical policy with encounter learning | Explicit owner feedback; validate GSK-09/10/11/12 |
| D06-04 | **Owner requirement:** No model training; finished models only | Stage 05 owner approval; GSK-12/13 |
| D06-05 | **Owner-approved:** Read-only, on-demand player party/bag/money projection with a UI fallback | Stage 03 policy amendment `AM03-05`; validate capture and field restrictions through GSK-14/22 |
| D06-06 | **Proposed:** incremental P0/P1/P2 development | Stage 01 milestones and 00 lean principle; milestone gates |
| D06-07 | **Proposed clarification to Stage 05:** one parent slot insufficient for battle-during-healing-during-exploration | Use bounded nested parent references or minimal stack with clear unwind; GSK-02/06/15; integration review |
| D06-08 | **Proposed:** no up-front detailed game walkthrough or per-town specialized skills | K1 vs observed world knowledge; source-leak check GSK-05/17 |
| D06-09 | **Owner-approved:** Goal-directed frontier selection and deferred side-path leads | No mandatory full-map exploration; GSK-19/20 |
| D06-10 | **Owner clarification:** Selective, high-value battle memory; significant losses update preparation | No exhaustive turn summaries in semantic memory; GSK-21 |

**Open questions (not blockers to Stage 07 research):**

- **GSK-Q01 — Resource adapter validation (policy settled):** Can the approved party/bag/money projection be read correctly and consistently in actual field/battle contexts? **Verify before enabling in production.** Use UI fallback for invalid/unavailable reads.
- **GSK-Q02 — Battle data fidelity:** Can Stage 03 extractor reliably supply menus and visible enemy facts during rapid battle text/animations? **Stage 03/04/07 test before trusted automated gym runs.** If unreliable, narrow to turn-by-turn battle action and reinspection.
- **GSK-Q03 — Skill nesting and budget granularity:** What small task representation best preserves interrupted parent tasks and cooldown/retry budgets? **Stage 05/08 integration.** Use explicit parent links once nesting exists; no workflow framework.
- **GSK-Q04 — Battle model split:** Is strategic LLM + lightweight tactical utility adequate versus pretrained typed/small LLM per meaningful turn? **Stage 07 matched runs.** Keep pluggable tactical adapter; do not promise model superiority.

**Stage 07 handoff:** Specify empirical gates, sample/episode definitions, policy treatment labels, evaluation budget/cost accounting and exact evidence for GSK-01–22. In particular, design the gym-defeat → memory → new plan → revised attempt test without injecting opponent knowledge. Preserve success/autonomy labeling and the owner’s “working first, optimization second” priority.

**Stage 08 handoff:** Integrate the owner-approved O1-NAV + read-only resource extension (`AM03-05`) and goal-directed exploratory lead model. Merge skill/task schema with existing `ActionRequest`, `ActionResult`, `ObservationRef`, nav data and Stage 05 task records. Resolve the parent-task nesting clarification; retain approved information-access distinctions. Only the integrated master spec may freeze concrete production interfaces.

### Revision notes (v1.1, 4 November 2026)

These changes carry explicit owner decisions: replace undirected blanket frontier exploration with directional, goal-guided frontier selection; store alternate leads for recovery; keep high-value battle memories rather than verbose permanent battle transcripts; approve UI-equivalent player-owned resources on demand; and explicitly reject LangGraph. All design techniques remain provisional until validated. The resource policy addition is also recorded in Stage 03's binding amendment `AM03-05`, avoiding an apparent conflict with its previous pending status.

## 16. Primary references and provenance

**Research checked 4 November 2026.** Public documentation/source describes capabilities and mechanics; it does not validate the installed runtime/ROM or the proposed Agent's battle competence. The moving `master` branch of pret/pokered is not pinned to the user's exact ROM build. Links below are developer research resources, *not an implicit grant to load full trainer tables or unseen maps into gameplay context*.

- **[S1]** PyBoy Pokémon Generation 1 wrapper docs: https://docs.pyboy.dk/plugins/game_wrapper_pokemon_gen1.html — party, inventory, money, and privileged mutators.
- **[S2]** PyBoy Gen 1 wrapper implementation: https://docs.pyboy.dk/_modules/pyboy/plugins/game_wrapper_pokemon_gen1.html — source shape, player fields and mutators. Strict projection remains required.
- **[S3]** pret/pokered overworld core: https://github.com/pret/pokered/blob/master/home/overworld.asm — warps, directional movement, ledges, encounters, and map transitions.
- **[S4]** pret/pokered trainer parties: https://github.com/pret/pokered/blob/master/data/trainers/parties.asm — development/test ground truth, not permitted current unseen enemy observation.
- **[S5]** Generation I game mechanics overview (secondary): https://bulbapedia.bulbagarden.net/wiki/Gen1 — historical battle differences to verify against ROM-specific code as needed.
- **[S6]** Generation I critical-hit mechanics (secondary): https://bulbapedia.bulbagarden.net/wiki/Critical_Hit — base-Speed-related odds; not a drop-in runtime damage calculator.
- **[S7]** pret/pokered field move names: https://github.com/pret/pokered/blob/master/data/moves/field_move_names.asm — field moves for later progression.

**No implementation, model evaluation, training or game execution has been performed in this research stage.** All JSON and scenario examples are illustrative.
