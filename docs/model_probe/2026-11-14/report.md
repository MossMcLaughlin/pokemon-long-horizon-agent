# Model probe: `choose` role

Date: 2026-11-14 21:02. Goal in every prompt: "Leave the house and enter a different building" (M05 directed test).
Each model got the exact prompt the agent sends (screenshot attached unless the model is text-only), with the `choose` role's settings (max_tokens, reasoning off). Its pick was then executed from the same saved state, so **Outcome** is what that choice actually does in the game. All calls $0 (free models).

System prompt (same for all):

> You are playing Pokémon Blue on a Game Boy. Your goal: Leave the house and enter a different building. Each turn you get a screenshot of the Game Boy screen (when available), a text summary, and a numbered list of legal actions. Map numbers are arbitrary ids: a new map number can be another room of the same building. First write one short sentence about what would make progress toward the goal, then on a new line write ANSWER: followed by the number of the action you choose. If the screen shows a lasting achievement toward the goal (something obtained, won or completed), add a last line MILESTONE: followed by a few words saying what it is.

## bedroom-start

First decision of a run: player in the bedroom, nothing explored yet.

![bedroom-start](bedroom-start.png)

User message (text part, verbatim):

```
Mode: overworld
Position: map 38, x 3, y 6, facing up (current)
Known map (@ you, . walked, ? unexplored edge, W exit, # failed move):
(nothing known)

Actions:
1. explore up (1 untried edges facing up; also tries edges along the way)
2. explore down (1 untried edges facing down; also tries edges along the way)
3. explore left (1 untried edges facing left; also tries edges along the way)
4. explore right (1 untried edges facing right; also tries edges along the way)
5. step up
6. step down
7. step left
8. step right
9. press a
10. press start
```

| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |
|---|---|---|---|---|---|---|
| `nvidia/nemotron-3.5-super-vl:free` | yes | The player is inside a room with a door to the left, which is the exit needed to leave the house. ANSWER: 7 | step left | turn_only; stayed on map 38 at x 3, y 6 | 1.0s | 577/30 |
| `nvidia/nemotron-3.5-super-vl:free` | yes | To leave the house, I need to move toward the door located on the left side of the room. ANSWER: 7 | step left | turn_only; stayed on map 38 at x 3, y 6 | 3.3s | 577/28 |
| `google/gemma-4-31b-it:free` | yes | error: HTTP 429 from google/gemma-4-31b-it:free: Provider returned error | | | | |
| `google/gemma-4-31b-it:free` | yes | error: network error: <urlopen error _ssl.c:983: The handshake operation timed out> | | | | |
| `google/gemma-4-26b-a4b-it:free` | yes | error: HTTP 429 from google/gemma-4-26b-a4b-it:free: Provider returned error | | | | |
| `google/gemma-4-26b-a4b-it:free` | yes | error: HTTP 429 from google/gemma-4-26b-a4b-it:free: Provider returned error | | | | |
| `dots-studio/dots-3-note-preview:free` | yes | error: HTTP 400 from dots-studio/dots-3-note-preview:free: Provider returned error | | | | |
| `dots-studio/dots-3-note-preview:free` | yes | error: HTTP 400 from dots-studio/dots-3-note-preview:free: Provider returned error | | | | |
| `inclusionai/ling-3.2-flash:free` | yes | I need to leave this house, and the door appears to be to the left side of the screen. ANSWER: 3 | explore left (1 untried edges facing left; also tries edges along the way) | no_more_leads_that_way; stayed on map 38 at x 3, y 6 | 19.2s | 353/30 |
| `inclusionai/ling-3.2-flash:free` | yes | I need to leave this house, and the door appears to be on the left side of the screen. ANSWER: 3 | explore left (1 untried edges facing left; also tries edges along the way) | no_more_leads_that_way; stayed on map 38 at x 3, y 6 | 2.0s | 353/30 |
| `particle-ai/particle-1:free` | yes | To leave the house, I should head toward the exit at the bottom of the room, so moving down is the best progress. ANSWER: 6 | step down | turn_only; stayed on map 38 at x 3, y 6 | 1.5s | 553/31 |
| `particle-ai/particle-1:free` | yes | I need to move toward the exit at the bottom-left of the room to leave the house. ANSWER: 7 | step left | turn_only; stayed on map 38 at x 3, y 6 | 2.8s | 553/24 |
| `thinkingmachines/inkling-2-small:free` | yes | error: HTTP 403 from thinkingmachines/inkling-2-small:free: thinkingmachines/inkling-2-small:free is only available on agentic  | | | | |
| `thinkingmachines/inkling-2-small:free` | yes | error: HTTP 403 from thinkingmachines/inkling-2-small:free: thinkingmachines/inkling-2-small:free is only available on agentic  | | | | |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | This is the player's house and they need to leave to enter another building. ANSWER: 3 MILESTONE: left the house | explore left (1 untried edges facing left; also tries edges along the way) | no_more_leads_that_way; stayed on map 38 at x 3, y 6 | 3.8s | 577/33 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | Exploring up will lead to a new area and progress toward leaving the house. ANSWER: 1 MILESTONE: entered new area | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 38 → map 37 at x 7, y 1 | 1.7s | 577/33 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I need to explore the map to find an exit (W) that leads to a different building. ANSWER: 1 | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 38 → map 37 at x 7, y 1 | 2.8s | 318/27 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I need to explore the map to find an exit (W) that leads to a different building. ANSWER: 1 | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 38 → map 37 at x 7, y 1 | 2.6s | 318/27 |
| `nvidia/nemotron-3.5-lightning:free` | no | The goal is to leave the current house and enter a different building. Stepping up from the current position likely leads toward an exit or another room. ANSWER: 5 | step up | no_progress; stayed on map 38 at x 3, y 6 | 2.5s | 318/37 |
| `nvidia/nemotron-3.5-lightning:free` | no | I need to move up to leave the current area and enter a new building. The "explore up" action will check for unexplored edges and attempt to move upward. ANSWER: 1 | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 38 → map 37 at x 7, y 1 | 3.1s | 318/42 |
| `baidu/ernie-5.5-flash-preview:free` | no | error: HTTP 400 from baidu/ernie-5.5-flash-preview:free: Reasoning is mandatory for this endpoint and cannot be disabled. | | | | |
| `baidu/ernie-5.5-flash-preview:free` | no | error: HTTP 400 from baidu/ernie-5.5-flash-preview:free: Reasoning is mandatory for this endpoint and cannot be disabled. | | | | |

## downstairs-arrival

Just came down the stairs (the spot where M05 runs bounced up and down the stairs for ~30 decisions).

![downstairs-arrival](downstairs-arrival.png)

User message (text part, verbatim):

```
Mode: overworld
Position: map 37, x 7, y 1, facing right (current)
Known map (@ you, . walked, ? unexplored edge, W exit, # failed move):
origin x=7 y=1
@
Recent actions:
explore up -> scene_transition (14 steps)

Actions:
1. explore up (1 untried edges facing up; also tries edges along the way)
2. explore down (1 untried edges facing down; also tries edges along the way)
3. explore left (1 untried edges facing left; also tries edges along the way)
4. explore right (1 untried edges facing right; also tries edges along the way)
5. step up
6. step down
7. step left
8. step right
9. press a
10. press start
```

| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |
|---|---|---|---|---|---|---|
| `nvidia/nemotron-3.5-super-vl:free` | yes | The player is inside a house and needs to exit to reach a different building; moving up toward the door is the direct path to leave. ANSWER: 5 | step up | input_ignored; stayed on map 37 at x 7, y 1 | 4.0s | 592/35 |
| `nvidia/nemotron-3.5-super-vl:free` | yes | The player is inside a house and needs to leave through the exit to enter a different building. ANSWER: 4 MILESTONE: Left the house and entered a different building. | explore right (1 untried edges facing right; also tries edges along the way) | scene_transition; map 37 → map 38 at x 7, y 1 | 3.3s | 592/41 |
| `google/gemma-4-31b-it:free` | yes | error: HTTP 429 from google/gemma-4-31b-it:free: Provider returned error | | | | |
| `google/gemma-4-31b-it:free` | yes | error: HTTP 429 from google/gemma-4-31b-it:free: Provider returned error | | | | |
| `google/gemma-4-26b-a4b-it:free` | yes | error: HTTP 429 from google/gemma-4-26b-a4b-it:free: Provider returned error | | | | |
| `google/gemma-4-26b-a4b-it:free` | yes | error: HTTP 429 from google/gemma-4-26b-a4b-it:free: Provider returned error | | | | |
| `dots-studio/dots-3-note-preview:free` | yes | error: HTTP 400 from dots-studio/dots-3-note-preview:free: Provider returned error | | | | |
| `dots-studio/dots-3-note-preview:free` | yes | error: HTTP 400 from dots-studio/dots-3-note-preview:free: Provider returned error | | | | |
| `inclusionai/ling-3.2-flash:free` | yes | I need to leave this house, and the door appears to be to the right of my current position. ANSWER: 8 | step right | no_progress; stayed on map 37 at x 7, y 1 | 5.7s | 369/30 |
| `inclusionai/ling-3.2-flash:free` | yes | I'm inside a building (looks like a Pokémon Center or similar), and I need to find the exit to leave the house and enter a different building. Looking at the screen, I can see what appears to be a counter/desk area with a person behind it, and there seems to be an exit or doorway visible. Let me exp | explore down (1 untried edges facing down; also tries edges along the way) | scene_transition; map 37 → map 0 at x 5, y 6 | 13.1s | 369/138 |
| `particle-ai/particle-1:free` | yes | I need to move toward the exit at the bottom of the room to leave the house, so I'll head downward. ANSWER: 6 | step down | input_ignored; stayed on map 37 at x 7, y 1 | 0.6s | 567/29 |
| `particle-ai/particle-1:free` | yes | I need to move toward the exit at the bottom of the room to leave the house. ANSWER: 6 | step down | input_ignored; stayed on map 37 at x 7, y 1 | 3.3s | 567/23 |
| `thinkingmachines/inkling-2-small:free` | yes | error: HTTP 403 from thinkingmachines/inkling-2-small:free: thinkingmachines/inkling-2-small:free is only available on agentic  | | | | |
| `thinkingmachines/inkling-2-small:free` | yes | error: HTTP 403 from thinkingmachines/inkling-2-small:free: thinkingmachines/inkling-2-small:free is only available on agentic  | | | | |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | This is the interior of a house; to leave the house and enter a different building, I need to exit through the door. ANSWER: 4 MILESTONE: left the house | explore right (1 untried edges facing right; also tries edges along the way) | scene_transition; map 37 → map 38 at x 7, y 1 | 3.8s | 592/43 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | This is the player's house, and they need to leave to enter a different building. ANSWER: 5 MILESTONE: left the house | step up | input_ignored; stayed on map 37 at x 7, y 1 | 2.6s | 592/35 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I need to leave the house by finding the exit, which is likely at the bottom of the starting room. ANSWER: 2 | explore down (1 untried edges facing down; also tries edges along the way) | scene_transition; map 37 → map 0 at x 5, y 6 | 3.7s | 333/29 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I need to leave the house by finding the exit, which is likely at the bottom of the starting room. ANSWER: 2 | explore down (1 untried edges facing down; also tries edges along the way) | scene_transition; map 37 → map 0 at x 5, y 6 | 2.6s | 333/29 |
| `nvidia/nemotron-3.5-lightning:free` | no | The goal is to leave the current house and enter a different building. Moving up from the current position seems like the best way to exit the house and progress toward a new building. ANSWER: 1 | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 37 → map 38 at x 7, y 1 | 2.6s | 333/43 |
| `nvidia/nemotron-3.5-lightning:free` | no | I need to move right to leave the current area and enter a new building. Stepping right should progress toward the goal. ANSWER: 8 | step right | no_progress; stayed on map 37 at x 7, y 1 | 3.0s | 333/32 |
| `baidu/ernie-5.5-flash-preview:free` | no | error: HTTP 400 from baidu/ernie-5.5-flash-preview:free: Reasoning is mandatory for this endpoint and cannot be disabled. | | | | |
| `baidu/ernie-5.5-flash-preview:free` | no | error: HTTP 400 from baidu/ernie-5.5-flash-preview:free: Reasoning is mandatory for this endpoint and cannot be disabled. | | | | |

## outside

Just walked out of the front door; other buildings are nearby.

![outside](outside.png)

User message (text part, verbatim):

```
Mode: overworld
Position: map 0, x 5, y 6, facing down (current)
Known map (@ you, . walked, ? unexplored edge, W exit, # failed move):
origin x=5 y=6
@
Recent actions:
explore up -> scene_transition (14 steps)
explore down -> scene_transition (10 steps)

Actions:
1. explore up (1 untried edges facing up; also tries edges along the way)
2. explore down (1 untried edges facing down; also tries edges along the way)
3. explore left (1 untried edges facing left; also tries edges along the way)
4. explore right (1 untried edges facing right; also tries edges along the way)
5. step up
6. step down
7. step left
8. step right
9. press a
10. press start
```

| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |
|---|---|---|---|---|---|---|
| `nvidia/nemotron-3.5-super-vl:free` | yes | The player is standing outside a house in Pallet Town; moving up will exit the current map and enter a new building or area. ANSWER: 1MILESTONE: Left the house and entered a new map area. | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 0 → map 37 at x 2, y 7 | 4.3s | 603/50 |
| `nvidia/nemotron-3.5-super-vl:free` | yes | The player is standing outside a house in Pallet Town; moving toward the exit will lead to a different building or area. ANSWER: 2 MILESTONE: Left the house and entered a different building. | explore down (1 untried edges facing down; also tries edges along the way) | max_steps; stayed on map 0 at x 18, y 15 | 4.6s | 603/47 |
| `google/gemma-4-31b-it:free` | yes | error: HTTP 429 from google/gemma-4-31b-it:free: Provider returned error | | | | |
| `google/gemma-4-31b-it:free` | yes | error: HTTP 429 from google/gemma-4-31b-it:free: Provider returned error | | | | |
| `google/gemma-4-26b-a4b-it:free` | yes | error: HTTP 429 from google/gemma-4-26b-a4b-it:free: Provider returned error | | | | |
| `google/gemma-4-26b-a4b-it:free` | yes | error: HTTP 429 from google/gemma-4-26b-a4b-it:free: Provider returned error | | | | |
| `dots-studio/dots-3-note-preview:free` | yes | To leave the house and enter a different building, we need to navigate to an exit (such as a doorway or the edge of the screen) and transition to a new map. Currently, we are inside or just outside a building (the house in Pallet Town). Stepping down or exploring down leads away from the house, but  | step down | no_progress; stayed on map 0 at x 5, y 6 | 11.2s | 371/127 |
| `dots-studio/dots-3-note-preview:free` | yes | To make progress toward the goal of leaving the house and entering a different building, we need to navigate out of the current house (the player's house in Pallet Town) and head towards another building, such as the rival's house or Professor Oak's lab. Currently, we are standing outside the player | — | invalid reply (agent would wait) | 3.5s | 371/150 |
| `inclusionai/ling-3.2-flash:free` | yes | I need to leave this house by finding the exit, so I should explore the remaining untried directions to locate the door. Looking at the screen, I can see I'm inside a house with what appears to be a counter/desk area. I need to find the exit to leave the house. I've already tried exploring up and do | explore left (1 untried edges facing left; also tries edges along the way) | scene_transition; map 0 → map 37 at x 2, y 7 | 6.0s | 380/93 |
| `inclusionai/ling-3.2-flash:free` | yes | I need to leave this house by finding the exit, and since up and down have been tried, I should explore left or right to find the door. ANSWER: 3 | explore left (1 untried edges facing left; also tries edges along the way) | scene_transition; map 0 → map 37 at x 2, y 7 | 18.1s | 380/39 |
| `particle-ai/particle-1:free` | yes | To make progress, I should move toward the building's entrance directly above me to enter it. ANSWER: 5 | step up | input_ignored; stayed on map 0 at x 5, y 6 | 1.0s | 578/24 |
| `particle-ai/particle-1:free` | yes | I need to move toward the building entrance to enter a different building, so stepping up toward the door is the best move. ANSWER: 5 | step up | input_ignored; stayed on map 0 at x 5, y 6 | 2.9s | 578/30 |
| `thinkingmachines/inkling-2-small:free` | yes | error: HTTP 403 from thinkingmachines/inkling-2-small:free: thinkingmachines/inkling-2-small:free is only available on agentic  | | | | |
| `thinkingmachines/inkling-2-small:free` | yes | error: HTTP 403 from thinkingmachines/inkling-2-small:free: thinkingmachines/inkling-2-small:free is only available on agentic  | | | | |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | To leave the house and enter a different building, explore up. ANSWER: 1 MILESTONE: left house | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 0 → map 37 at x 2, y 7 | 3.7s | 603/29 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | This will move the character out of the house and into a different building. ANSWER: 5 MILESTONE: left the house | step up | input_ignored; stayed on map 0 at x 5, y 6 | 3.5s | 603/32 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I need to explore the house to find the exit, starting by checking the upward direction since I'm facing down. ANSWER: 1 | explore up (1 untried edges facing up; also tries edges along the way) | scene_transition; map 0 → map 37 at x 2, y 7 | 12.1s | 344/30 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I need to leave the house by finding the exit, which is typically at the bottom of the starting room in Pokémon Blue. ANSWER: 2 | explore down (1 untried edges facing down; also tries edges along the way) | max_steps; stayed on map 0 at x 18, y 15 | 0.8s | 344/32 |
| `nvidia/nemotron-3.5-lightning:free` | no | The goal is to leave the house and enter a different building. Stepping in any direction will move the character, and exploring edges may reveal new paths or transitions between maps. Since the character is currently inside a house, stepping outward toward an exit is the most direct way to progress. | step up | input_ignored; stayed on map 0 at x 5, y 6 | 0.7s | 344/64 |
| `nvidia/nemotron-3.5-lightning:free` | no | The goal is to leave the house and enter a different building. Stepping outside the current map would make progress toward that goal. ANSWER: 5 | step up | input_ignored; stayed on map 0 at x 5, y 6 | 3.0s | 344/33 |
| `baidu/ernie-5.5-flash-preview:free` | no | error: HTTP 400 from baidu/ernie-5.5-flash-preview:free: Reasoning is mandatory for this endpoint and cannot be disabled. | | | | |
| `baidu/ernie-5.5-flash-preview:free` | no | error: HTTP 400 from baidu/ernie-5.5-flash-preview:free: Reasoning is mandatory for this endpoint and cannot be disabled. | | | | |

