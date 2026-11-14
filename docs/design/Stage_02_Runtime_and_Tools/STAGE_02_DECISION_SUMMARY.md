# Stage 02 — Runtime & Tools: Decision Summary

**Date:** 3 November 2026  
**Status:** Proposed for owner review; Stage 01 inherited provisionally; observation policy remains open for Stage 03.

## The five main recommendations

1. **Keep Python + PyBoy.** Prefer one small Python application rather than introducing a service, multi-process emulator, LangGraph runtime or custom UI framework. PyBoy already provides frame advancement, input buttons, screen data, tile maps, game-wrapper access and save states. These are documented capabilities, **not yet demonstrated against our actual ROM/Mac**. [Official PyBoy API](https://docs.pyboy.dk/api/pyboy.html)
2. **Use a single Runtime/Runner to own PyBoy.** The Agent decides, the Controller defines bounded actions, the Runner physically sends every input and advances every frame, and the Environment reads coherent snapshots. This eliminates timing/input races and allows stale decisions to be rejected.
3. **Evaluate PyBoy 2.9.0, then pin a tested version.** PyPI lists 2.9.0 released 30 Oct 2026, with macOS universal2 wheels; it also states 2.7.1 was yanked because Pokémon Red/Blue dialogue broke. A current version isn't automatically a working one: verify wrapper, dialogue, screen/window and save/restore with our ROM first. [PyPI release history](https://pypi.org/project/pyboy/)
4. **Do not solve manual takeover by allowing untracked keyboard input.** Distinguish manual/testing from autonomous runs. During a model request the emulator should not advance, and any old answer must be discarded after takeover. Native window responsiveness without ticks needs an actual test. A separate manual session from a coherent checkpoint is an acceptable simple fallback; hot takeover is optional until proven.
5. **Checkpoint the *entire* running task, not just the emulator.** Save PyBoy state together with agent plan/memory, run ID, observation/epoch, version/config and event-log position at safe action boundaries. Commit as a complete bundle and roll back to the last valid checkpoint after an ambiguous crash; never blindly replay an uncertain button action.

## Recommended starting stack

| Keep initially | Add only if research/measurements justify it |
|---|---|
| Python 3.11/3.12 candidate, PyBoy, uv lockfile, pytest, stdlib JSON/dataclasses/logging | Pydantic for complex model outputs; OpenCV for needed image processing; LangGraph for orchestration; a separate GUI/web stack; local VLM serving |

Use the existing PyCharm / uv workflow. Keep ROMs, save files, state snapshots, local secrets and large logs out of Git. Do not replace the current repository without auditing its manual play, save management, dependency configuration and script coupling.

## One important runtime discovery

Published PyBoy source indicates `tick(0)` **does not operate as a regular event-processing tick**, and `no_input=True` bypasses native window event handling. Therefore it would be incorrect to promise that an SDL window stays responsive while a remote LLM runs with game time frozen. We need a short macOS experiment. **This is the main Stage 02 usability uncertainty**, not a reason to create threads/processes immediately. [Published PyBoy source](https://docs.pyboy.dk/_modules/pyboy/pyboy.html)

## Proposed minimal runtime shape

```text
Agent (goal + decision)
       ↓
Controller (bounded action)
       ↓
Runner (sole PyBoy owner, buttons, frame clock, checkpoint, mode gate)
       ↕
Environment (immutable, frame-referenced observations)
       ↓
Observed result → Agent

Manual mode: explicit authority change; stale decisions rejected.
Test fixture mode: privileged mutations isolated from autonomous gameplay.
```

## What must be tested before the next implementation decisions

- **Version/ROM:** Current title, Gen 1 wrapper recognition, PyBoy 2.9.0 startup, macOS wheel and window rendering.
- **Input:** Facing versus stepping, held button release, doorway transition and dialogue/cutscene event handling.
- **Window controls:** Close/Stop and manual request during a delayed model response; verify no extra frames and no hidden inputs.
- **Checkpoint:** Save/restore with matching agent memory; interrupted save and crash-after-action handling.
- **Old codebase:** Read-only Git/module/dependency audit to decide reuse vs a small replacement core.

**No test results are claimed.** The full report contains the API capability matrix, two runtime alternatives plus a rejected third, sample ownership/contracts, two failure/interrupt sequences, detailed save recovery policy, and twelve concrete feasibility experiments.

## Owner review

**Recommended:** Provisionally accept the small, single-owner Python/PyBoy runtime and checkpoint principles. Leave final observation data sources for **Stage 03** and timing/dialgoue action logic for **Stage 04**. No blocking questions are needed to continue research; exact ROM/PyBoy/Python details can be collected at the first implementation calibration.

[Full document](STAGE_02_RUNTIME_AND_TOOLS_SPEC.md)
