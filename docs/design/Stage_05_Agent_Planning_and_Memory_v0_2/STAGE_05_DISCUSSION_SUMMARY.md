# Stage 05 — Decision Summary (v0.2, Owner Scope Integrated)

**Status:** Discussion draft. User has explicitly approved the **no model training/fine-tuning** constraint; the rest of Stage 05 remains under review. Inherits Stage 03 v1.1 O1-NAV and Stage 04 bounded Controller behavior.

## The decision

**Build the harness, not new ML models.** Use one planning Agent with structured goals and memory; deterministic code handles routine tasks, and **existing finished/pretrained models** provide optional strategic, semantic, visual or bounded-choice decisions. Models should be interchangeable behind a small inference adapter, even though their quality, modalities and cost will vary. **No supervised training, RL training, fine-tuning, imitation learning or online model-weight adaptation.**

## Core assignments

| Need | Preferred default | Interchangeable alternative |
|---|---|---|
| Navigate a known route | BFS/Dijkstra over the Agent's learned map | No model needed |
| Execute buttons, read text, stop on interruption | Environment + Controller deterministic logic | No inference unless perception ambiguous |
| Heal / common battle choice | Rules and expected-value checks | Finished typed-decision or compact text model if it beats rules |
| Choose from ambiguous menu options | Rule when obvious; model for genuine semantic ambiguity | Jev or existing small text LLM, both bounded to visible choices |
| Interpret unfamiliar character, building, UI | Evidence + learned memory | On-demand pretrained VLM |
| Interpret quest, set subgoals, recover strategic plan | Existing general text LLM | Another pretrained general/compact model if evaluated successfully |

## Model plug-in rules

- Model roles: **`plan`**, **`choose`** and **`interpret`**. One existing model may cover several; not every model needs to support every role.
- Adapters normalize request/response schemas, modality, provider-specific syntax, cost/latency and errors. They do **not** access raw PyBoy, issue button actions, expand observation permissions or update weights.
- Agent validates each proposal against the current observation/epoch, allowed actions and goal. A model swap is a config change where the replacement model supports the role; success is not guaranteed.
- Use a simple Python dispatcher first. Do not introduce LangGraph, independent agents or a large plugin framework without evidence that they simplify the real system.

## Memory and interruptions

The Agent's **working**, **spatial**, **semantic**, **gameplay** and **episodic** memory may evolve during play. It learns buildings, NPCs, traversed routes and new quest clues by storing source-grounded facts, **not by training a model**. Map ID/X/Y readings are approved; semantic names and routes stay Agent-owned. A wild battle suspends travel; a battle policy completes it, current position is refreshed, then travel resumes or replans.

## Evaluation and what remains provisional

Compare **finished** model backends and deterministic baselines on the same checkpoints/observations. Measure valid decisions, completion, abstention/unsafe choices, time, total inference cost, retries, and code complexity. Test that a different provider can be swapped in without rewriting the Agent, and that failures do not accidentally send buttons. No training-data pipeline is proposed.

**Approved:** No model training. **Proposed for later approval:** One logical Agent, small policy router, memory structures, model roles, specific model selection and routing thresholds. No question blocks Stage 06 research.
