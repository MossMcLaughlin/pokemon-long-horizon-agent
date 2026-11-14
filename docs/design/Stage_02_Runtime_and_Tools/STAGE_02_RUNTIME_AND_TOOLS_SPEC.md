# Pokémon Blue Agent — Stage 02: Runtime, Emulator & Development Tools

**Version:** 0.1 — provisional domain technical specification  
**Date of research:** 3 November 2026  
**Review status:** Awaiting project-owner review; proposals only, not frozen production interfaces  
**Upstream:** Approved Stage 00 charter and research protocol; Stage 01 accepted provisionally with general Pokémon knowledge (K1) as the default. Observation tiers O0/O1/O2 remain open until Stage 03.  
**Downstream:** Stages 03 (Environment), 04 (Controller), 05 (Agent), 07 (Evaluation), 08 (master synthesis), 09 (implementation workflow).

## 1. Purpose, scope and boundaries

**Question:** What is the smallest reliable runtime that can run Pokémon Blue, expose controlled observations, accept bounded controller requests, support visible/manual debugging, maintain a coherent timeline across saves and interruptions, and be developed reproducibly on the existing Python/macOS workflow?

**Stage 02 does decide provisionally:** a single-process runtime baseline, which component owns the emulator, the minimal tool stack, proposed control modes, candidate checkpoint semantics, and empirical tests needed before implementation.

**Stage 02 does not decide:** screen-only versus hybrid agent observations, party/inventory/map field allowlists, dialogue decoding, step timing constants, model/provider, pathfinding, definitive Pydantic schemas, or whether the old repository is reusable. These require later stages or an actual repository inspection.

**Status discipline:** Documentation-verified (D) means a current public API/source supports a claim; historically observed (H) means the previous project reported it; proposed (P) is a design recommendation; test required (T) denotes behavior not demonstrated with the user's ROM, Mac, and pinned package. None of the runtime experiments below has been performed in this stage. No ROM, old repository checkout, or local machine hardware report was available. The document files from earlier stages were available and reviewed.

### Requirement traceability

| Stage 01 requirements | Runtime responsibility |
|---|---|
| REQ-F01 | Load declared Pokémon Blue ROM and record ROM, package, and runtime identity |
| REQ-F02 | Isolate game-changing PyBoy APIs; evaluated progression only through Game Boy inputs |
| REQ-F05 | Offer eight button primitives and bounded emulated waiting through one executor |
| REQ-F09 | Enforce one owner of PyBoy, one frame clock, one accepted input writer |
| REQ-F18 | Persist coherent emulator + agent/task timeline; reject incompatible restore |
| REQ-F19 | Manual mode/takeover, pending-decision cancellation, and assistance labeling |
| REQ-N01/N12 | Small Python-first dependency set and developer workflow |
| REQ-N02/N03/N06/N07 | Bounded run, meaningful trace, repeatable fixtures, non-destructive assets |

## 2. Evidence-led emulator capability matrix

**Source baseline:** PyPI reports **PyBoy 2.9.0**, published **30 October 2026**, with macOS universal2 wheels for multiple CPython versions including 3.11–3.14. PyPI lists **2.7.1 as yanked because a Pokémon Red/Blue dialogue-window bug made it unplayable** [S1, S2]. **Recommendation:** benchmark 2.9.0 as the candidate and pin only after the actual ROM + manual/dialogue tests pass; do not claim the previous installed version was the cause of the older bugs. The PyBoy documentation website is live, not a verified snapshot of the 2.9.0 wheel. Tag-match any source-specific assumptions before coding.

| Capability / documented API | Evidence and authority | Read/write / runtime role | Uncertainty or validation required |
|---|---|---|---|
| `PyBoy(rom, window=..., no_input=..., fast_mode=...)` | [S3], current API: init signature & modes | Creates emulator; `window="SDL2"` for manual candidate, `"null"` for headless; `no_input` gates native events | Run on user's macOS; verify physical window, focus, close, native input; test `no_input` effects |
| `tick(count=1, render=True, sound=True)` | [S3, S4] | **Mutates game time** and may process game inputs; only Runner calls it | Calibrate movement frame boundaries; batch tick renders final frame only; verify whether events can be handled during network wait |
| `button_press`, `button_release`, `button`, `send_input` | [S3, S4] | **Gameplay-mutating** input operations; only via controlled Runner/Controller path | Verify press persistence, next-tick release, edge behavior and different game modes. Avoid mixing duration helpers with manual press/release until calibrated |
| `screen.image`, `screen.ndarray` | [S3] | Screen observation, not a game action; `(144, 160, 4)` RGBA buffer documented | Frame freshness, copying buffers, palette compatibility, render cadence; Stage 03 chooses representation |
| `tilemap_background`, `tilemap_window`, `get_sprite`/`game_area` | [S3, S5] | Hardware-derived read views, candidate observation source | Pixel/tile provenance and classification is Stage 03; tile ids are not universal semantic labels |
| `game_wrapper` automatic cartridge-title detection | [S3, S6] | Wrapper exposes game-specific APIs | Verify active wrapper is actually Pokémon Gen 1, not generic; source checks `POKEMON BLUE`/`POKEMON RED` [S7] |
| `game_wrapper.party`, `.inventory`, `.money` | [S6, S7] | Reads Pokémon-specific RAM; potential **observation only if approved** in Stage 03 | Confirm fields and correctness against UI on actual ROM; don't expose from Runner directly to Agent before policy approval |
| `game_wrapper.start_game`, `reset_game` | [S6] | **Mutating setup/reset** convenience for test/setup modes only | Wrapper `start_game` skips intro and consumes ticks; distinguish labeled playable-start fixture from agent gameplay |
| `.set_party`, `.set_inventory`, `.warp`, `.start_*_battle`, `.set_badge`, `.set_event_flag`, `pyboy.memory[...] = ...`, GameShark | [S6, S7] | **Privileged mutations**, **not** agent-facing gameplay tools | Only explicit isolated fixture/evaluation authority, not accessible to Agent/Controller, independent approval to enable in a test |
| `save_state(file_like)` / `load_state(file_like)` | [S3] | Save/restore **emulator state**, not agent's Python memory/model context | Check exact same-version restoration; saved frame counters, input queue, graphical state, and native files. Never assume save covers external state |
| `stop(save=True, ...)` | [S3, S4] | Lifecycle; default writes cartridge RAM for applicable games | Distinguish `.ram` from emulator `.state`; protect original local save assets and use explicit output paths |
| `set_emulation_speed(0)` | [S3] | Unlimited emulation rate when actively ticking, *not* autonomous scheduling or proof of correct timing | Benchmark unlimited/manual speed; start with `fast_mode=False` unless performance measurements justify changing accuracy |
| `tick(...)` return bool | [S3] | `False` indicates emulation ended | Test native-window close, headless stop, and cleanup handling; do not equate a stale screenshot to a running session |
| PyPI distribution support | [S1, S2] | Package availability, not actual installation proof | Record exact Python/architecture/OS; validate `uv sync`, wheel import and SDL startup on user's machine |

**Important source-level caveat:** In the presently published source, `tick(0)` skips the internal `_tick()` loop and returns a default `False` value after `_post_tick`; it is **not a documented window-event pump**. The same source gates native window event handling on `no_input`. Therefore neither `tick(0)` nor `no_input=True` should be casually treated as a solution for responsive window closing and hot manual takeover while game time is frozen [S4]. This conclusion is from current source inspection, not a local execution test.

## 3. Runtime shapes and provisional selection

| Candidate | Implementation shape | Advantages | Costs / limits | Recommendation |
|---|---|---|---|---|
| **A. Single Python process, one synchronous Runner + separate model wait** | Runner exclusively owns PyBoy; Environment reads snapshots; Controller requests buttons/ticks; Agent computes a decision only on a frozen observation | Fewest moving parts, straightforward debugging and checkpoints, compatible with `uv run`/PyCharm | Native SDL window responsiveness while awaiting remote model requires verification; a blocking network call in the same thread may freeze its UI | **Preferred baseline**, subject to event/window test |
| **B. Same process, dedicated emulator-owning worker thread and command mailbox** | One thread alone owns PyBoy; model requests handled independently; bounded commands and frozen observation IDs cross queue | Potentially responsive window during inference; no simultaneous PyBoy mutation | Thread/window-main-thread requirements on macOS, race/queue complexity, shutdown, checkpoint consistency | **Contingent** on documented A limitations; do not introduce preemptively |
| **C. Separate emulator process / service** | IPC messages, multi-process state and renderer | Potential isolation if platform GUI insists on separate event loop | IPC/serialization, lifecycle and crash coordination, multi-process debugging, more code | **Reject for MVP** unless A and B empirically fail |

**Proposed architecture:** One Python application with a narrow `Runner` object as the **sole holder of the raw PyBoy instance**. The Controller is the sole *logical gameplay action author*; the Runner is the sole *physical executor* of emulator input and frame advancement. The Agent never sees a PyBoy reference. Environment and Evaluator receive only carefully controlled read views/snapshots; explicit test mode has its own privileged fixture capability.

```text
                     Agent / planner (chooses goal, actions, model calls)
                         | action + expected observation/epoch
                         v
              Controller (action semantics + bounded monitoring)
                         | structured press/release/tick requests
                         v
         RUNNER — sole PyBoy owner / input executor / frame clock
           |              |                 |               |
         PyBoy         snapshots          checkpoint      mode gate
           |              |                 |               |
   Game Boy button    Environment       emulator+agent   MANUAL / AGENT /
   inputs & ticks     observation       state bundle     STOPPED / TEST
            \______________|_________________/ 
                            |
                     action result + evidence
                            |
                     Agent updates plan

External model responses are advice, never a second input writer.
Native window key events must not bypass the mode gate during an evaluated AGENT run.
```

### Ownership and invariants

- **One clock:** only Runner may call `tick`; do not start a background tick loop while the Agent is thinking. Emulator time advances only during explicit execution or declared manual operation. Wall-clock API wait is measured independently from emulated frames.
- **One input writer:** Runner serializes Controller/manual inputs. Native window keys must be physically gated or the session must be designated MANUAL/ASSISTED. Agent mode cannot honestly claim single-writer control if untracked keyboard events can be applied by PyBoy directly.
- **Atomic decision context:** every observation carries immutable `run_id`, `timeline_epoch`, `observation_id`, `frame_count` and snapshot provenance; decisions refer to that context. Runner rejects mismatched epochs or stale observation IDs.
- **Controlled mode switch:** after manual takeover request, cancel or invalidate pending decisions, finish/cancel current bounded action safely, release held buttons, increment epoch, label assistance, then accept manual controls. Never resume autonomy silently.
- **No privileged gameplay:** game memory mutation, warp, trainer-battle injection and similar operations only exist in explicit `TEST_FIXTURE` authority; evaluator introspection cannot leak into Agent observations.
- **Shutdown:** release buttons, stop accepting commands, seal log/checkpoint if safe, call PyBoy `stop` with explicit save policy. Ensure `finally` on Python exceptions and terminal signals. In-process catastrophic crashes cannot guarantee cleanup; last committed checkpoint is the recovery boundary.

## 4. Runtime modes and visual/manual operation

Proposed state transitions, with triggers and scoring effect:

| Mode | Purpose | Authorized input | Transition consequence |
|---|---|---|---|
| `INITIALIZING` | Open ROM, verify wrapper/metadata | Setup only; no agent | Cannot issue gameplay decisions |
| `MANUAL` | User directly plays/tests; SDL keyboard or mediated buttons | Human only | Not an autonomous episode |
| `AGENT` | Autonomous episode from declared start | Controller → Runner only | No native keyboard bypass; action + model decision evidence retained |
| `MANUAL_TAKEOVER` | Switch authority after request/interrupt | Pause/drain/cancel, release inputs; then human | Mark episode assisted; increment epoch |
| `TEST_FIXTURE` | Construct isolated controlled cases | Authorized test fixture helper | Cannot be labeled autonomous success |
| `STOPPING`/`STOPPED` | Shutdown | No new gameplay actions | Flush/close consistently |

**Default visible experience:** Keep the existing PyBoy window as the first *manual-play* viewer (especially if it already works on this Mac). A headless `window="null"` agent test can inspect screenshots and provide a small last-frame preview/log without extra GUI dependencies. For simultaneously visible, automated play, attempt SDL2 with an input gate after the smoke test. Do not introduce a web dashboard or React/Electron shell just to show the game.

**During a remote LLM request:** take a frozen snapshot, release game controls, do not tick the emulator, await model response, then check epoch and observation ID before executing. However, window responsiveness/close events may depend on PyBoy's tick/event handling. This is a **documented tradeoff, not a solved API claim**. Run a dedicated test; if the window hangs, prefer a headless emulator plus developer-controlled snapshot viewer or decoupled model request, rather than adding simultaneous emulator writers. For a window close from PyBoy, interpret `tick` returning `False` as stop and cancel any pending action; also expose a separate explicit developer Stop control in cases where the native window event cannot be polled while paused.

**Manual takeover during model inference — two safe implementations:**

1. **Lowest complexity:** A separate explicit *manual mode/session* started from a coordinated checkpoint. In `AGENT` mode, manual requests end autonomous scoring, invalidate outstanding decisions, save a coherent checkpoint, and restart/transition into a regular manual PyBoy window if hot input switching is not safely supported. Not literally hot takeover, but reliable and auditable.
2. **Optional true hot takeover:** If a one-process, input-gated SDL2 path can be verified, transition authority in place by releasing inputs, disabling agent execution and routing human commands through the same Runner queue. Do not require this more complex path as a first milestone if separate-mode manual operation satisfies actual debugging needs.

`no_input=True` is documented as disabling user input and appears to skip window-event handling in the current source. Test its effect on native window close; do **not** promise a working close button in that mode without demonstration [S3, S4].

## 5. Candidate internal runtime interface (not a frozen API)

The following are **semantic candidates** for Stages 03 and 04 to refine, not implementation prescriptions:

```python
# Illustrative types only; not production code.
class ObservationRef:
    run_id: str
    timeline_epoch: int
    observation_id: int
    frame_count: int

class RuntimeRequest:
    expected_ref: ObservationRef
    action_id: str
    requested_op: str      # primitive or bounded Controller-owned helper
    limits: dict           # emulated frame and progress bounds

class RuntimeResult:
    action_id: str
    before: ObservationRef
    after: ObservationRef
    status: str            # observed outcome / interrupted / timed_out / stopped
    frames_advanced: int
    evidence_refs: list[str]

class Runner:
    def snapshot(self, requested_fields: set[str]): ...
    def execute(self, request: RuntimeRequest) -> RuntimeResult: ...
    def switch_mode(self, requested_mode: str): ...
    def save_checkpoint(self, reason: str): ...
    def restore_checkpoint(self, checkpoint_id: str): ...
    def stop(self): ...
```

Only the Controller understands action semantics like `step(direction)` or `advance_dialogue`; Runner accepts low-level serialized operations and provides coherent frames/snapshots. An observation should carry **what was read and at which frame**, not an unearned assertion that the underlying state is fully known. Timeout and action-result types will be specified by Stage 04. Avoid both Pydantic *and* a homegrown schema validation layer unless empirical need exists. For the baseline, `dataclasses` and standard `json` may be enough; use Pydantic only if model/tool output validation demonstrably simplifies code.

### Scenario A: moving down enters the stairs/doorway

1. Agent sees observation `run=R, epoch=7, observation=42, frame=1200`, requests Controller `step(down)` with finite limits.
2. Controller asks Runner for a press/release/wait sequence. Runner advances frames and permits internal intermediate snapshot checks; only Runner touches PyBoy.
3. Instead of exactly one tile of displacement, a scene transition begins. Runner returns a newer snapshot; Controller classifies `interrupted: scene_changed` with evidence and frame interval.
4. Action terminates normally and returns to Agent. The Agent updates location belief and chooses a new action from the current observation. There is **no fatal exception** for a legitimate transition and no false report of a completed tile move.
5. If mode remains unknown after a bounded settling period, return `uncertain/timeout` and inspect rather than pressing Down repeatedly.

### Scenario B: manual takeover while model request is outstanding

1. Runner captures `epoch=7, obs=42`; model request starts on frozen state, with no emulator ticks.
2. Human requests takeover through the application's explicit command interface. Runner increments epoch to 8, rejects further agent actions, marks run assisted, and releases active button inputs.
3. Manual mode is entered via verified hot routing or coherent checkpoint/reopen. Human gameplay occurs only under MANUAL authority.
4. Model reply for `(epoch=7, obs=42)` arrives; Runner rejects it as `STALE_DECISION`, including the canceled request ID in logs. No stale button is sent.
5. If the user later starts an autonomous episode, it gets a new declared run state and label; manual play never silently resumes automated scoring.

## 6. Save, resume and crash consistency

A PyBoy `.state` is **not** a complete agent checkpoint. It does not by itself guarantee compatible Python memory, goals, pending decisions, model context, action ledger or configuration; cartridge battery-backed `.ram` is distinct from PyBoy's save-state file [S3].

**Recommended candidate: generation-based checkpoint bundle**, committed only at a safe, idle **action boundary** (no held button, no pending partially executed macro). A single manifest points to coordinated components:

```text
checkpoints/<id>/
  emulator.state       # PyBoy save_state bytes
  agent.json           # goal/subgoal, memory, task stack, known map, current plan
  runtime.json         # ROM hash/title; Python/PyBoy/package/config versions;
                       # run ID, episode label, observation/epoch/frame, last committed action,
                       # selected observation/knowledge policy, RNG/seed metadata if available
  manifest.json        # file SHA-256s, schema version, commit flag and event-log offset
```

**Commit protocol candidate:** quiesce → release all pressed buttons and tick enough to deliver release (measured) → capture confirmed observation → serialize emulator and agent/runtime into a **temporary new generation** → flush/fsync when appropriate → hash/validate → atomically rename the completed generation or manifest pointer → append `checkpoint_committed`. Never overwrite the only known-good checkpoint. A manifest written last prevents incomplete generations from appearing valid. Cross-file rename is not a universal transaction; recovery must verify hashes and completion before loading. Keep event log offsets and a checkpoint ID so a resumed run knows which prior events belong to the restored timeline.

**Recovery rules:**

- At a normal clean restart, load only a completed, compatible bundle; validate ROM hash, emulator major/minor compatibility or explicit migration policy, config/schema, and agent state. Do not assume `.state` portability across versions without a test.
- If an unexpected crash occurs **after a button action but before its outcome was logged**, mark the uncommitted interval ambiguous. Restore the **last committed bundle** and start a new timeline epoch. Do **not** blindly replay a cached controller action or declare the unacknowledged action successful.
- If checkpoint creation fails, retain the previous good generation and return explicit failure. If the emulator still runs, keep it in a safe controlled mode; do not pretend the new checkpoint succeeded.
- Recorded resumed episodes must carry `resumed_from`, `checkpoint_id`, any wall-clock interruption and a changed epoch. The owner-approved Stage 01 scoring policy determines whether the resumed run remains part of the same autonomous causal episode.
- If save contents and agent memory conflict, **stop for inspection**; do not auto-repair by hallucinating party/location/quest state.
- Cartridge `.ram` files and original save states supplied by the user must not be overwritten by test mode. Configure test data paths explicitly, or use file-like ROM/state streams where appropriate.

**Consistency experiments:** Save at a known stable scene; change location/party through legitimate inputs; restore and compare screen, accessible allowed state, frame/epoch identity and next-action behavior. Repeat after manual takeover, between action submission and result, and after deliberately aborting a temporary checkpoint. Version portability is *not* assumed. Test held-button cleanup on checkpoint restore.

## 7. Developer environment and dependency decisions

**Proposed minimal baseline (do not install anything yet):**

| Layer | Baseline | Why / addition trigger |
|---|---|---|
| Language | CPython 3.11 or 3.12, selected after inspecting user's Mac and previous project | Mature library support and published 2.9.0 universal2 wheels [S2]; exact interpreter must be pinned, not assumed |
| Emulator | PyBoy 2.9.0 **candidate**, pin after smoke/regression tests | Extant wrapper, timing and state APIs; **avoid yanked 2.7.1** [S1] |
| Environment/packaging | `uv`, `pyproject.toml`, committed `uv.lock`, isolated `.venv` | Existing user workflow; deterministic dependency resolution. `uv sync --locked` checks lock consistency [S8] |
| Tests | `pytest` plus standard fixtures and `tmp_path` | Clear unit and integration tests without adding an agent framework; use an explicit scratch-only test directory [S9] |
| Schema/data | `dataclasses`, `typing`, `json`, `pathlib`, `hashlib`, `logging`/JSONL, `time` | Standard library should cover initial runtime and checkpoint metadata; optional Pydantic for validated model/tool output later |
| Images | PyBoy screen's Pillow/NumPy support; add direct image libs only for manipulation | PyBoy returns image and array views; avoid OpenCV unless Stage 03 proves simpler screen methods insufficient [S3] |
| Model access | Small configurable HTTP/API adapter (provider decided Stage 05) | Calls are not needed for emulator tests; do not make runtime depend on a particular model orchestration framework |
| GUI/display | PyBoy SDL2 for manual mode; `window="null"` for headless | Avoid new GUI stack until window/input-gate test establishes need |
| Storage | Local files: checkpoint bundle, JSON/JSONL traces, selectively saved screenshot artifacts | No database, Redis, Docker, cloud VM, video pipeline or web dashboard for MVP |

**Developer commands are prospective, not executed:** `uv sync --locked --extra dev`, `uv run --locked pytest`, and `uv run --locked python -m <entrypoint>` after the project declares the extras/entrypoint. Pin Python in `.python-version` and record interpreter architecture and macOS release. Dependencies and package checks should be tested on the user's machine. Use hardware conditional language: Mac CPU/GPU/RAM and hosted/local inference are not yet benchmarked. An Apple Silicon Mac permits investigating local inference in Stage 05, but does not mandate it. No LangChain/LangGraph or third-party plugin is required to control PyBoy.

**Reproducibility/security:** Record selected PyBoy/Python versions, ROM SHA-256 (not ROM bytes), source commit, run configuration and observation tier. Keep ROMs, `.env`/secrets, saved `.state`/`.ram`, temporary video, screenshots and debug logs out of version control unless intentionally checked in as lawful, small test fixtures. Config load must not print API keys. Don't redistribute copyrighted ROMs with the repository; use a locally supplied ROM.

## 8. Existing-repository audit and rebuild decision

**Status:** The previous repository is **not present for inspection**. Earlier conversations report successful manual emulation and save support, and failures in a tightly coupled starter route. These are historical reports, not a completed audit or proven API regression.

**Read-only audit before any migration:**

1. Record working tree and Git state: `git status --short`, active branch, recent commits, remotes (without exposing tokens), `.gitignore`, tracked large files; do not reset/stash/clean automatically.
2. Review `pyproject.toml`, lockfile, Python version, project entrypoints and imports; identify installed PyBoy version; compare 2.9.0 API and potential upgrade risk.
3. Trace existing `manual`, `doctor`, `play` commands. Verify in a **copy/sandbox**, not by altering live saves: open ROM, display window, press/release, capture screenshot, load declared checkpoint.
4. Identify canonical emulator-owner path and whether multiple modules call `tick`/`button`/write memory directly. Enumerate latent duplicated timing and action logic.
5. Inspect `starter.py` and related scripts for route-specific assumptions, hard-coded frame waits, dialogue caps, map-transition exceptions and stale state; retain failure logs/checkpoint artifacts as regression evidence.
6. Identify saves, checkpoints, ROMs, local `.env`, secrets, ignored output folders, media sizes and whether tests mutate shared paths.
7. Read existing unit/integration tests, recorded action logs and failures. Re-run only safe non-destructive tests against copies/isolated file paths after obtaining permission to execute.
8. Report **keep / adapt / remove** per module with expected changed lines, regression coverage and remaining unknowns; only then make rebuild-versus-reuse recommendation.

**Decision criteria:**

| Strategy | Select when | Risk / constraint |
|---|---|---|
| **A. Replace the fragile core in current repo** (preferred *if audit supports*) | Existing manual PyBoy lifecycle, saves, logs and packaging are sound and share no unavoidable architecture conflicts | Preserve Git and useful assets; delete old route code only after tests prove replacement |
| **B. Selective migration inside a clean package under current repo** | Useful individual modules exist but old control flow has heavy coupling | Need one canonical runtime eventually, not two competing implementations |
| **C. New repository** | Audit shows pervasive unfixable coupling or test-contaminating layout and selective reuse costs more than rebuilding | Explicit owner approval, safe transfer of assets/history/config, no deletion of old repo |

**No mass rewrite authorized by Stage 02.** The current project should remain unchanged until Stage 09 approval.

## 9. Low-cost feasibility/calibration plan

The following are *proposed experiments*, not measured game facts or finalized pass-rate thresholds. Each uses the actual Pokémon Blue ROM, recorded SHA-256, chosen PyBoy wheel, Python/macOS versions, a copied save/start state, and a test-specific working directory. Capture command, key frames/screenshots, observed output, elapsed emulated frames, wall time and error trace. Use `pytest` for deterministic data tests; lightweight manual protocol where GUI involved.

| ID | Experiment / prerequisite | Procedure and recorded evidence | Provisional interpretation / fallback |
|---|---|---|---|
| **RT-T01** | Boot & wrapper; ROM and fresh/copy save | Instantiate 2.9.0 in null/SDL2, record cartridge title/wrapper type, render screenshot, stop without original save mutation | Pass if correct ROM and Pokémon Gen 1 wrapper recognized; fallback investigate ROM title/compatibility, not hard-coded RAM reads |
| **RT-T02** | Button edges, direction vs step; known stable overworld fixture | For each direction and selected pulse lengths: press/tick/release/tick, record facing, movement and frames; repeat with opposite start orientations | Produce measured pulse guidance for Stage 04; no assumed “4 frames = tile”; classify `facing_changed` separately |
| **RT-T03** | Door/stairs transition; existing house fixture | Bounded Down action near stairs; collect intermediate observed modes, frame IDs, final scene, any held inputs | Pass if transition reported as legitimate outcome, never fatal; fallback shorter pulse/inspection interval |
| **RT-T04** | Mom / Oak mixed dialogue; playable opening | Compare raw A press/release sequences with waits; capture text page changes and Oak approach in multiple text speeds | Pass if test collector does not skip choices/pages and never waits through interactive dialogue; Stage 03/04 own final algorithms |
| **RT-T05** | Render sampling; stable + changing scene | Compare `tick(N, render=True)` against `N × tick(1, render=True)` and verify intermediate event visibility | If intermediate mode lost, mandate shorter inspection windows for Controller; skip rendering only in proven-safe intervals |
| **RT-T06** | Native window / pause / takeover; macOS display | Compare SDL2 with/without `no_input`; run a deliberately delayed mock model response; try window close and manual request while emulated frames remain unchanged | If SDL window is unresponsive or native keys bypass control, use separate manual/headless sessions or verified event routing; never infer safe hot handoff |
| **RT-T07** | `tick(0)` event handling; SDL2 with close request | Verify source conclusion that zero-count tick is not a usable event pump; log return value, frame count and close responsiveness | Prefer documented stop path or alternative viewer; do not rely on undocumented behavior |
| **RT-T08** | Save/restore + failure injection; copied fixture | Save coordinated bundle, perform gameplay actions, restore, compare current observation; simulate crash before action result and interrupted temporary checkpoint | Accept only consistent restore from last committed bundle; fallback rollback, never auto-replay uncertain action |
| **RT-T09** | Abort and held-input cleanup | Interrupt during held A/direction, close window/raise exception, try fresh run and mode takeover | Ensure button release and no stale pending command; if cannot guarantee, restart from safe checkpoint |
| **RT-T10** | Install/compatibility; actual Mac hardware | `uv sync --locked`, import PyBoy, screen, SDL2, run pytest on copied fixture; record OS, chip, Python, wheel and dependencies | Keep supported compatible version pinned; avoid upgrading blindly if a version shows regression |
| **RT-T11** | Profile baseline; small deterministic inputs | Measure emulated frames, wall latency, images collected and output size for null vs SDL2, limited vs unlimited speed | Inform optimization only after full correctness; avoid fast mode/unbounded skips initially |
| **RT-T12** | Provenance + role separation; mock Agent | Attempt stale action after epoch change and a mutation call from agent-facing interface; verify rejection and labeled manual/run mode | Any agent-exposed direct mutation or accepted stale request is a **hard failure** |

Stage 07 will assign sample sizes, numerical confidence/accuracy/reliability thresholds and cost limits. A **hard policy gate** already applies to T12 and the non-destructive handling of ROMs/saves; pass/fail does not depend on a benchmark percentage.

## 10. Risks, uncertainties, and guardrails

| Risk | Severity | Evidence | Mitigation / research owner |
|---|---|---|---|
| Window/event loop freezes while waiting on network without ticks | High usability | Source supports zero-tick/event caveat [S4], local behavior untested | RT-T06/T07; separate visual/manual operation if necessary; Stage 02/04 |
| Two input paths (native keyboard + programmatic) invalidate autonomy | High correctness | `no_input` and window input source [S3, S4] | Strict mode gating, provenance, separated sessions if necessary; Stage 02/07 |
| Crash loses an action acknowledgment | High consistency | Design reasoning; external agent memory not saved by PyBoy | Last complete checkpoint rollback, epoch/version and event-log position; Stage 02/05/07 |
| PyBoy version upgrade introduces ROM-specific regression | Medium–high | 2.7.1 withdrawn for Pokémon dialogue bug [S1] | Pin after tests; small compatibility matrix; Stage 02/04 |
| Save-state bundle inconsistently restores queued inputs/graphics | Medium–high | Not established by docs | RT-T08/T09; avoid mid-action snapshot; Stage 02 |
| Unapproved RAM/mutating wrapper access | High evaluation integrity | Wrapper exposes game mutation APIs [S6, S7] | Capability isolation, allowlist only if Stage 03 approved; Stage 03/07 |
| Overbuilding threads, GUI, schema and cloud infrastructure | High project cost | Baseline already supports required emulation primitives [S3] | Stay with Candidate A; add only after measured deficit; Stage 08 |
| Old repository actually contains useful stable runtime | Medium schedule | Previous manual-mode success (H) | Audit before reset/new repo; Stage 09 |

## 11. Decision handoff and requested amendments

**D02-01 — PROPOSED:** Retain single-process Python + PyBoy, with one Runner holding raw emulator and controlling frame advancement. **Evidence:** Published APIs + historical manual play; **Falsifier:** documented macOS/event constraints or measured runtime failures that cannot be solved with small fixes. **Owner:** Stage 02 / architect; **Review:** Stage 08.

**D02-02 — PROPOSED:** PyBoy **2.9.0 candidate**, pinned after local boot, wrapper and dialogue regression tests. **Evidence:** PyPI releases [S1, S2]. **Fallback:** compatible supported release that passes tests; explicitly avoid yanked 2.7.1.

**D02-03 — PROPOSED:** Separate `MANUAL`, `AGENT` and `TEST_FIXTURE` authority; no undetected native input during autonomous evaluation. **Evidence:** Stage 01 run-label policy and PyBoy event model. **Fallback:** checkpoint-mediated mode switches instead of hot takeover.

**D02-04 — PROPOSED:** Save a versioned bundle of PyBoy state, agent/memory and runtime metadata at safe action boundaries, commit manifest last, rollback ambiguous in-flight actions rather than replay them. **Evidence:** PyBoy save-state contract plus transactional reasoning; **Falsifier:** RT-T08, requires further design if restore inconsistency found.

**D02-05 — PROPOSED:** Minimal dependencies: Python/uv/PyBoy/pytest, standard library metadata; defer Pydantic, OpenCV, framework, desktop dashboard and local inference stack until later evidence. **Evidence:** actual interfaces and user workflow; **Falsifier:** Stage 03/05 prototypes show significant code or reliability savings.

**D02-06 — PROPOSED:** Audit the current repository before recommending selective cleanup vs rewrite, and preserve all user assets/history. **Evidence:** historical reports alone do not prove every module bad; **Review:** Stage 09 following audit.

**Unresolved / required downstream handoff**

| ID | Unresolved item | Owner, trigger and next evidence | Contingency |
|---|---|---|---|
| RT-Q01 | SDL2 native input/window closing while the model waits without emulated ticks | Stage 02 calibration before settling visible Agent UI | Headless automated mode, explicit Stop, separate manual session |
| RT-Q02 | Actual ROM hash, current PyBoy/Python version and macOS hardware | Stage 09 setup/audit; RT-T01/T10 before initial coding milestone accepted | Remain hardware/version conditional |
| RT-Q03 | Approved observation tier/allowlist (O0/O1/O2) | **Stage 03, Level C owner decision** before Stage 08 | Runtime supplies raw observations internally without exposing forbidden fields |
| RT-Q04 | Exact button hold/release timing and event-detection cadence | Stage 04 after RT-T02–T05 | Bounded conservative actions returning uncertainty |
| RT-Q05 | Whether PyBoy/agent state can be checkpointed coherently with queued inputs | Stage 02/05/07, RT-T08/T09 | Snapshot only when all actions fully ended; rollback to earlier stable bundle |
| RT-Q06 | Existing repo reuse feasibility | Stage 09 read-only repository audit | Build new core inside old repo if reusable; no destructive migration |

**Cross-document handoff:** Stage 03 can rely on Runner-owned immutable snapshots and a yet-to-be-approved observation allowlist, but must not expose game-wrapper writers. Stage 04 can rely on a single physical input executor, must define bounded action status fields and calibration-driven timing, and cannot assume a door transition is erroneous. Stage 05 must reject stale decisions and persist goal/memory at coordinated checkpoints. Stage 07 must separately test runtime mechanics, autonomy integrity and resumed episodes. Stage 08 resolves the candidate pseudotypes and the window/manual-mode choice using experimental evidence.

**Stage 02 gate:** Accept provisionally if the owner approves the single-owner runtime, minimal Python stack, asset-preserving audit plan, checkpoint consistency principle, and the explicit experimental caveat about SDL window/event handling. **No production code is authorized and no empirical tests have been reported as completed.**

## 12. Sources and retrieval notes

Sources inspected **3 November 2026**. Official docs may track a moving version; source URLs must be checked against the **selected PyBoy release tag** during implementation. This report does not claim verification of the user's pinned installed PyBoy or Pokémon Blue ROM. All source-derived capability claims are supported by the references below.

- **[S1]** PyPI PyBoy releases and yanked notice (live release history, including 2.9.0 released 2026-10-30): https://pypi.org/project/pyboy/
- **[S2]** PyPI pinned 2.9.0 distribution/wheels: https://pypi.org/project/pyboy/2.9.0/
- **[S3]** Official PyBoy API documentation (constructor, tick, inputs, screen, stop, save/load, window backends): https://docs.pyboy.dk/api/pyboy.html
- **[S4]** Official published PyBoy source documentation (`tick` and native event handling; `count=0` caveat): https://docs.pyboy.dk/_modules/pyboy/pyboy.html
- **[S5]** Official PyBoy tilemap API: https://docs.pyboy.dk/api/tilemap.html
- **[S6]** PyBoy Pokémon Gen 1 wrapper reference: https://docs.pyboy.dk/plugins/game_wrapper_pokemon_gen1.html
- **[S7]** Published Gen 1 wrapper source (`enabled`, mutation functions and tile maps): https://docs.pyboy.dk/_modules/pyboy/plugins/game_wrapper_pokemon_gen1.html
- **[S8]** uv locking and syncing: https://docs.astral.sh/uv/concepts/projects/sync/
- **[S9]** pytest temporary directory fixtures: https://docs.pytest.org/en/stable/how-to/tmp_path.html

**No code, repository, ROM, PyBoy installation or saved game was modified or executed during this research stage.**
