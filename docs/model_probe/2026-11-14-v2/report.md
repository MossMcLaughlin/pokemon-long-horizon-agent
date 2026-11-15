# Model probe: `choose` role

Date: 2026-11-14 21:32. Goal in every prompt: "Leave the house and enter a different building" (M05 directed test).
Each model got the exact prompt the agent sends (screenshot attached unless the model is text-only), with the `choose` role's settings (max_tokens, reasoning off). Its pick was then executed from the same saved state, so **Outcome** is what that choice actually does in the game. All calls $0 (free models).

Choose system prompt (same for all):

> You are playing Pokémon Blue on a Game Boy. Your goal: Leave the house and enter a different building. Each turn you get a screenshot with a red coordinate grid (numbers on top are x, numbers on the left are y; you stand in the cell given by your Position), a text summary with your plan and memory, and a numbered list of legal actions. Prefer going straight to what you can see: if the door, stairs, person or path you want is on screen, answer GO x y with its grid cell. Doors and stairs take you to another map when you walk onto or through them; to leave through a doorway at the edge of a room, GO to the cell just past it. Use explore only when nothing useful is visible. Map numbers are arbitrary ids: a new number can be another room of the same building. Write one short sentence about what you see and what makes progress, then on a new line ANSWER: followed by an action number, or ANSWER: GO x y. Only if the screen text confirms a lasting achievement (something obtained, won or completed), add a last line MILESTONE: and a few words.

Planner system prompt (`plan` role, nvidia/nemotron-3-ultra-550b-a55b:free):

> You are the planner for an agent playing Pokémon Blue on a Game Boy. Goal: Leave the house and enter a different building. You never press buttons. An action picker reads your plan every turn and chooses moves: it can walk straight to a grid cell it sees on screen (GO x y), explore a direction, use known exits, and press buttons. Map numbers are arbitrary ids: a new number can be another room of the same building. Using the facts below, reply with exactly three parts:
> SITUATION: one or two sentences on where the player is and what has happened so far.
> PLAN: one to three short numbered steps toward the goal.
> NEXT: the single immediate target for the picker, as concrete as possible (a direction, a known exit, or grid x y of something seen).
> Stay under 120 words.

## bedroom-start

First decision of a run: player in the bedroom, nothing explored yet.

![bedroom-start](bedroom-start.png)

Planner input (verbatim):

```
Why you are asked now: start of run.

Mode: overworld
Position: map 38, x 3, y 6, facing up
Known part of this map (@ you, . walked, ? unexplored edge, W exit, # failed move):
(nothing known)
```

Planner reply:

```
SITUATION: The player is inside their house (map 38) at coordinates (3,6) facing up. Nothing has been explored yet.

PLAN:
1. Walk south to find the exit door.
2. Use the exit to leave the house.
3. Enter a different building (likely the neighbor's house or Professor Oak's lab).

NEXT: GO 3 7
```

Choose user message (text part, verbatim; the screenshot above is attached):

```
Mode: overworld
Position: map 38, x 3, y 6, facing up
Current plan (from the planner, decision 1):
SITUATION: The player is inside their house (map 38) at coordinates (3,6) facing up. Nothing has been explored yet.

PLAN:
1. Walk south to find the exit door.
2. Use the exit to leave the house.
3. Enter a different building (likely the neighbor's house or Professor Oak's lab).

NEXT: GO 3 7
Recent events:
#1 new plan (start of run)
Known part of this map (@ you, . walked, ? unexplored edge, W exit, # failed move):
(nothing known)

Actions:
1. GO x y: walk straight to a cell you can see (answer ANSWER: GO x y)
2. explore up (walk into unexplored area that way)
3. explore down (walk into unexplored area that way)
4. explore left (walk into unexplored area that way)
5. explore right (walk into unexplored area that way)
6. step up
7. step down
8. step left
9. step right
10. press a
11. press start
```

| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |
|---|---|---|---|---|---|---|
| `nvidia/nemotron-3.5-super-vl:free` | yes | I see the player inside their house at (3,6) facing up, with a door visible at (1,6) to the left; walking toward it will progress toward leaving the house. ANSWER: GO 1 6I see the player inside their house at (3,6) facing up, with a door visible at (1,6) to the left; walking toward it will progress  | go to x 1, y 6 | arrived; stayed on map 38 at x 1, y 6 | 2.8s | 828/100 |
| `nvidia/nemotron-3.5-super-vl:free` | yes | I see the player inside their house at (3,6) facing up, with a door visible to the left at x=1, y=6-7. To leave the house and progress toward entering a different building, I should walk toward that door. ANSWER: GO 1 6ANSWER: GO 1 6 | go to x 1, y 6 | arrived; stayed on map 38 at x 1, y 6 | 3.0s | 828/73 |
| `inclusionai/ling-3.2-flash:free` | yes | I see the interior of my house with furniture (TV, computer, etc.) but no visible door yet; the floor extends south and east, so I'll explore downward to find the exit. ANSWER: explore down | — | invalid reply (agent would wait) | 9.5s | 797/48 |
| `inclusionai/ling-3.2-flash:free` | yes | I'm inside my house with furniture visible but no door in sight yet, so I'll explore the unexplored area to the south to find the exit. ANSWER: explore down | — | invalid reply (agent would wait) | 3.2s | 797/40 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | I see a door to the left and a staircase ahead, which are the exit options from this house. ANSWER: GO 1 6 | go to x 1, y 6 | arrived; stayed on map 38 at x 1, y 6 | 0.6s | 828/32 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | I see a door to the left and a staircase ahead, which are the ways out of this house. ANSWER: GO 1 6 | go to x 1, y 6 | arrived; stayed on map 38 at x 1, y 6 | 3.4s | 828/32 |
| `particle-ai/particle-1:free` | yes | I see the player standing in the house with a TV to the left and stairs to the right; walking down toward the exit at the bottom is the way out. ANSWER: GO 3 7 | go to x 3, y 7 | arrived; stayed on map 38 at x 3, y 7 | 3.5s | 782/41 |
| `particle-ai/particle-1:free` | yes | The player is standing in the house with a TV to the north and a doorway/exit area to the left; walking down and left toward the exit leads outside. ANSWER: GO 3 7 | go to x 3, y 7 | arrived; stayed on map 38 at x 3, y 7 | 3.5s | 782/41 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I see the player's starting room in Pallet Town (map 38) at position (3,6) facing up. The plan indicates the exit door is to the south, so I need to walk down to find it. ANSWER: GO 3 7 | go to x 3, y 7 | arrived; stayed on map 38 at x 3, y 7 | 4.1s | 553/58 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I see the starting room of the player's house (map 38) with the character at position (3,6) facing up. The plan indicates I need to walk south to find the exit door, so I'll move down one cell to (3,7). ANSWER: GO 3 7 | go to x 3, y 7 | arrived; stayed on map 38 at x 3, y 7 | 2.3s | 553/66 |
| `nvidia/nemotron-3.5-lightning:free` | no | I'm at the starting position in my house (map 38). I need to find the exit door to leave. Since I'm facing up and need to go south to find the exit, I'll move to the cell just south of my current position. ANSWER: GO 3 7 | go to x 3, y 7 | arrived; stayed on map 38 at x 3, y 7 | 2.7s | 553/63 |
| `nvidia/nemotron-3.5-lightning:free` | no | I'm at the starting position in my house (map 38) at (3,6) facing up. I need to find the exit door to leave the house. Since I'm facing up and need to go south to find the exit, I should explore that direction first. Looking at the map layout, I'm at the origin point. To head south toward the exit,  | — | invalid reply (agent would wait) | 5.0s | 553/148 |

## downstairs-arrival

Just came down the stairs (the spot where M05 runs bounced up and down the stairs for ~30 decisions).

![downstairs-arrival](downstairs-arrival.png)

Planner input (verbatim):

```
Why you are asked now: arrived on a different map.

Mode: overworld
Position: map 37, x 7, y 1, facing right
You came onto map 37 from map 38 at decision 1, arriving at x 7, y 1 (first visit). Going back the way you came returns to map 38.
Current plan (from the planner, decision 1):
SITUATION: The player is inside their house (map 38) at coordinates (3,6) facing up. Nothing has been explored yet.

PLAN:
1. Walk south to find the exit door.
2. Use the exit to leave the house.
3. Enter a different building (likely the neighbor's house or Professor Oak's lab).

NEXT: GO 3 7
Maps you know:
map 38 (start): 13 cells walked, entered 0 times; exits: (6,1) right -> map 37
map 37: 1 cells walked, entered 1 times; exits: none found yet
Recent events:
#1 new plan (start of run)
#1 map 38 -> map 37 at x 7, y 1 (first visit)
Known part of this map (@ you, . walked, ? unexplored edge, W exit, # failed move):
origin x=7 y=1
@
Recent actions:
#1 explore up (walk into unexplored area that way) -> scene_transition (14 steps)

Your previous plan (decision 1):
SITUATION: The player is inside their house (map 38) at coordinates (3,6) facing up. Nothing has been explored yet.

PLAN:
1. Walk south to find the exit door.
2. Use the exit to leave the house.
3. Enter a different building (likely the neighbor's house or Professor Oak's lab).

NEXT: GO 3 7
```

Planner reply:

```
SITUATION: The player has just exited their house (map 38) and arrived on map 37 (Pallet Town) at coordinates (7,1), facing right. This is the first visit to the overworld.

PLAN:
1. Explore the overworld to locate nearby buildings (neighbor's house to the north, Professor Oak's lab to the south).
2. Enter a different building.

NEXT: explore up
```

Choose user message (text part, verbatim; the screenshot above is attached):

```
Mode: overworld
Position: map 37, x 7, y 1, facing right
You came onto map 37 from map 38 at decision 1, arriving at x 7, y 1 (first visit). Going back the way you came returns to map 38.
Current plan (from the planner, decision 2):
SITUATION: The player has just exited their house (map 38) and arrived on map 37 (Pallet Town) at coordinates (7,1), facing right. This is the first visit to the overworld.

PLAN:
1. Explore the overworld to locate nearby buildings (neighbor's house to the north, Professor Oak's lab to the south).
2. Enter a different building.

NEXT: explore up
Maps you know:
map 38 (start): 13 cells walked, entered 0 times; exits: (6,1) right -> map 37
map 37: 1 cells walked, entered 1 times; exits: none found yet
Recent events:
#1 new plan (start of run)
#1 map 38 -> map 37 at x 7, y 1 (first visit)
#2 new plan (arrived on a different map)
Known part of this map (@ you, . walked, ? unexplored edge, W exit, # failed move):
origin x=7 y=1
@
Recent actions:
#1 explore up (walk into unexplored area that way) -> scene_transition (14 steps)

Actions:
1. GO x y: walk straight to a cell you can see (answer ANSWER: GO x y)
2. explore up (walk into unexplored area that way)
3. explore down (walk into unexplored area that way)
4. explore left (walk into unexplored area that way)
5. explore right (walk into unexplored area that way)
6. step up
7. step down
8. step left
9. step right
10. press a
11. press start
```

| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |
|---|---|---|---|---|---|---|
| `nvidia/nemotron-3.5-super-vl:free` | yes | I am standing just outside my house in Pallet Town, with the house visible to my left and open grass ahead; moving right will take me toward the rest of town where other buildings are located. ANSWER: 9 | step right | no_progress; stayed on map 37 at x 7, y 1 | 2.0s | 972/47 |
| `nvidia/nemotron-3.5-super-vl:free` | yes | I am inside my house in Pallet Town, standing near the exit door at the top of the screen; walking through that doorway will leave the house and enter a different building. ANSWER: GO 7 0 MILESTONE: Left the house and entered Pallet Town overworld | go to x 7, y 0 | scene_transition; map 37 → map 38 at x 7, y 1 | 2.9s | 972/62 |
| `inclusionai/ling-3.2-flash:free` | yes | I see the overworld of Pallet Town with my character at (7,1), a house wall/door to the left, and what looks like a building entrance or path ahead. The plan is to explore and find a different building to enter, and I can see a structure to the south (around y=4-5) that looks like a building with a  | go to x 4, y 5 | no_way_closer_found; stayed on map 37 at x 3, y 6 | 7.3s | 944/140 |
| `inclusionai/ling-3.2-flash:free` | yes | I see the overworld of Pallet Town with my sprite at (7,1), a house wall/door structure to the north at row 0, and another building with a door visible to the south around (3,4)-(4,5). The plan says to explore and find a different building to enter; the building to the south looks like a clear targe | go to x 4, y 4 | no_way_closer_found; stayed on map 37 at x 5, y 3 | 8.0s | 944/150 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | You see the Pallet Town overworld with a house to the south and Professor Oak's lab to the north, allowing you to choose which building to enter next. ANSWER: GO 7 0 | go to x 7, y 0 | scene_transition; map 37 → map 38 at x 7, y 1 | 0.8s | 972/44 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | You see a house interior with a door at the bottom left, a TV, and a person standing near a window at (7,1). ANSWER: GO 7 0 | go to x 7, y 0 | scene_transition; map 37 → map 38 at x 7, y 1 | 3.1s | 972/40 |
| `particle-ai/particle-1:free` | yes | I see the player standing just outside a house in Pallet Town, with a path leading south toward other buildings. Moving down along the path will let me reach and enter a different building. ANSWER: GO 7 2 | go to x 7, y 2 | arrived; stayed on map 37 at x 7, y 2 | 3.4s | 915/46 |
| `particle-ai/particle-1:free` | yes | I'm standing outside my house in Pallet Town, with the house door just above me and a path leading down toward other buildings. I'll head down to find a different building to enter. ANSWER: explore down | — | invalid reply (agent would wait) | 3.2s | 915/44 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I see the overworld of Pallet Town with grass, trees, and buildings visible; the neighbor's house is to the north and Professor Oak's lab to the south, so I'll head toward the lab entrance. ANSWER: GO 7 5 | go to x 7, y 5 | arrived; stayed on map 37 at x 7, y 5 | 3.8s | 697/54 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I see Pallet Town with grass, trees, and buildings visible; Professor Oak's lab is to the south and the rival's house is to the north, so I'll head toward the lab entrance. ANSWER: GO 7 5 | go to x 7, y 5 | arrived; stayed on map 37 at x 7, y 5 | 3.4s | 697/51 |
| `nvidia/nemotron-3.5-lightning:free` | no | I'm at the edge of the map at (7,1) facing right. I can see the starting position and need to explore to find buildings. The plan is to locate Professor Oak's lab or the neighbor's house. Let me explore right to see what's in that direction. ANSWER: explore right | — | invalid reply (agent would wait) | 2.6s | 697/65 |
| `nvidia/nemotron-3.5-lightning:free` | no | I'm at the starting position in Pallet Town (map 37) at coordinates (7,1), facing right. I need to explore to find buildings to enter. The plan is to locate the neighbor's house to the north or Professor Oak's lab to the south. Let me start by exploring upward to see what's in that direction. ANSWER | — | invalid reply (agent would wait) | 2.9s | 697/80 |

## outside

Just walked out of the front door; other buildings are nearby.

![outside](outside.png)

Planner input (verbatim):

```
Why you are asked now: arrived on a different map.

Mode: overworld
Position: map 0, x 5, y 6, facing down
You came onto map 0 from map 37 at decision 2, arriving at x 5, y 6 (first visit). Going back the way you came returns to map 37.
Current plan (from the planner, decision 2):
SITUATION: The player has just exited their house (map 38) and arrived on map 37 (Pallet Town) at coordinates (7,1), facing right. This is the first visit to the overworld.

PLAN:
1. Explore the overworld to locate nearby buildings (neighbor's house to the north, Professor Oak's lab to the south).
2. Enter a different building.

NEXT: explore up
Maps you know:
map 38 (start): 13 cells walked, entered 0 times; exits: (6,1) right -> map 37
map 37: 11 cells walked, entered 1 times; exits: (3,7) down -> map 0
map 0: 1 cells walked, entered 1 times; exits: none found yet
Recent events:
#1 new plan (start of run)
#1 map 38 -> map 37 at x 7, y 1 (first visit)
#2 new plan (arrived on a different map)
#2 map 37 -> map 0 at x 5, y 6 (first visit)
Known part of this map (@ you, . walked, ? unexplored edge, W exit, # failed move):
origin x=5 y=6
@
Recent actions:
#1 explore up (walk into unexplored area that way) -> scene_transition (14 steps)
#2 explore down (walk into unexplored area that way) -> scene_transition (10 steps)

Your previous plan (decision 2):
SITUATION: The player has just exited their house (map 38) and arrived on map 37 (Pallet Town) at coordinates (7,1), facing right. This is the first visit to the overworld.

PLAN:
1. Explore the overworld to locate nearby buildings (neighbor's house to the north, Professor Oak's lab to the south).
2. Enter a different building.

NEXT: explore up
```

Planner reply:

```
SITUATION: The player has transitioned from Pallet Town (map 37) to Route 1 (map 0) at coordinates (5,6), facing down. This is the first visit to Route 1. The goal is to enter a building, which requires returning to Pallet Town.

PLAN:
1. Return to Pallet Town (map 37) via the known exit to the north.
2. Enter Professor Oak's Lab (south of spawn) or the rival's house (north of spawn).

NEXT: GO 5 3
```

Choose user message (text part, verbatim; the screenshot above is attached):

```
Mode: overworld
Position: map 0, x 5, y 6, facing down
You came onto map 0 from map 37 at decision 2, arriving at x 5, y 6 (first visit). Going back the way you came returns to map 37.
Current plan (from the planner, decision 3):
SITUATION: The player has transitioned from Pallet Town (map 37) to Route 1 (map 0) at coordinates (5,6), facing down. This is the first visit to Route 1. The goal is to enter a building, which requires returning to Pallet Town.

PLAN:
1. Return to Pallet Town (map 37) via the known exit to the north.
2. Enter Professor Oak's Lab (south of spawn) or the rival's house (north of spawn).

NEXT: GO 5 3
Maps you know:
map 38 (start): 13 cells walked, entered 0 times; exits: (6,1) right -> map 37
map 37: 11 cells walked, entered 1 times; exits: (3,7) down -> map 0
map 0: 1 cells walked, entered 1 times; exits: none found yet
Recent events:
#1 new plan (start of run)
#1 map 38 -> map 37 at x 7, y 1 (first visit)
#2 new plan (arrived on a different map)
#2 map 37 -> map 0 at x 5, y 6 (first visit)
#3 new plan (arrived on a different map)
Known part of this map (@ you, . walked, ? unexplored edge, W exit, # failed move):
origin x=5 y=6
@
Recent actions:
#1 explore up (walk into unexplored area that way) -> scene_transition (14 steps)
#2 explore down (walk into unexplored area that way) -> scene_transition (10 steps)

Actions:
1. GO x y: walk straight to a cell you can see (answer ANSWER: GO x y)
2. explore up (walk into unexplored area that way)
3. explore down (walk into unexplored area that way)
4. explore left (walk into unexplored area that way)
5. explore right (walk into unexplored area that way)
6. step up
7. step down
8. step left
9. step right
10. press a
11. press start
```

| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |
|---|---|---|---|---|---|---|
| `nvidia/nemotron-3.5-super-vl:free` | yes | I am on Route 1 (map 0) at (5,6), facing down, with Pallet Town to the north. The plan is to return to Pallet Town via the northern exit to enter a building there. ANSWER: GO 5 3I am on Route 1 (map 0) at (5,6), facing down, with Pallet Town to the north. The plan is to return to Pallet Town via the | go to x 5, y 3 | scene_transition; map 0 → map 37 at x 2, y 7 | 3.8s | 1081/114 |
| `nvidia/nemotron-3.5-super-vl:free` | yes | I am on Route 1 (map 0) at (5,6), facing down, with Pallet Town to the north. The plan is to return to Pallet Town via the northern exit to enter a building there. ANSWER: GO 5 3I am on Route 1 (map 0) at (5,6), facing down, with Pallet Town to the north. The plan is to return to Pallet Town via the | go to x 5, y 3 | scene_transition; map 0 → map 37 at x 2, y 7 | 3.2s | 1081/114 |
| `inclusionai/ling-3.2-flash:free` | yes | I see a house directly ahead with its door at (5,5), one step up from my position at (5,6). Walking into the door will enter the building, achieving the goal. ANSWER: GO 5 5 | go to x 5, y 5 | scene_transition; map 0 → map 37 at x 2, y 7 | 13.4s | 1055/52 |
| `inclusionai/ling-3.2-flash:free` | yes | I see a house directly ahead with its door at (5,5), which is the nearest building entrance visible. ANSWER: GO 5 5 | go to x 5, y 5 | scene_transition; map 0 → map 37 at x 2, y 7 | 4.7s | 1055/35 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | I see the player's house on map 0, and the door is visible at (5,4). Going up to the door will allow entry into the house, progressing toward the goal of entering a building. ANSWER: GO 5 4 | go to x 5, y 4 | scene_transition; map 0 → map 37 at x 2, y 7 | 0.8s | 1081/54 |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | I see the player's house on map 0, and the goal is to enter a building, which requires returning to Pallet Town (map 37) via the known exit to the north. ANSWER: GO 5 3 | go to x 5, y 3 | scene_transition; map 0 → map 37 at x 2, y 7 | 3.5s | 1081/52 |
| `particle-ai/particle-1:free` | yes | I see a building with a door directly north of me; walking onto the door will enter it. ANSWER: GO 5 5 | go to x 5, y 5 | scene_transition; map 0 → map 37 at x 2, y 7 | 3.0s | 1025/28 |
| `particle-ai/particle-1:free` | yes | I'm standing in front of a building with a door at (5,5), which is the entrance to a house. Walking up into the doorway will take me inside. ANSWER: GO 5 5 | go to x 5, y 5 | scene_transition; map 0 → map 37 at x 2, y 7 | 3.0s | 1025/43 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I'm on Route 1 (map 0) at position (5,6) facing down. The plan says to return to Pallet Town (map 37) via the exit to the north, which is at (5,3) based on the known map connection. ANSWER: GO 5 3 | go to x 5, y 3 | scene_transition; map 0 → map 37 at x 2, y 7 | 3.8s | 806/68 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no | I'm on Route 1 (map 0) at position (5,6) facing down. The plan says to return to Pallet Town (map 37) via the exit to the north, which should be at the top of this map. ANSWER: GO 5 3 | go to x 5, y 3 | scene_transition; map 0 → map 37 at x 2, y 7 | 2.7s | 806/63 |
| `nvidia/nemotron-3.5-lightning:free` | no | I'm at the starting position on Route 1 (map 0) at coordinates (5,6) facing down. The goal is to return to Pallet Town (map 37) to enter a building. The planner indicates the exit to Pallet Town is to the north. I need to move north to reach the exit. ANS: GO 5 5 | — | invalid reply (agent would wait) | 3.1s | 806/77 |
| `nvidia/nemotron-3.5-lightning:free` | no | I'm at the starting position on Route 1 (map 0), having just arrived from Pallet Town. The goal is to return to Pallet Town to enter a building. I need to go north to exit Route 1 back to Pallet Town. ANS: 1 | — | invalid reply (agent would wait) | 3.0s | 806/58 |

