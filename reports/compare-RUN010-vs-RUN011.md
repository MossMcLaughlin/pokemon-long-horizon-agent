# RUN010 vs RUN011

**Progress:** RUN010 2 story milestones (furthest: Won a trainer battle); RUN011 6 (furthest: Received the POKéDEX).

At the furthest shared milestone (Won a trainer battle): RUN010 102 calls, RUN011 61 calls (-40%).

## Story milestones (cumulative calls / tokens / wall minutes)

| Milestone | RUN010 | RUN011 | Calls change |
|---|---|---|---|
| Got a starter Pokémon | 83 / 259,418 / 8.0 | 39 / 105,956 / 3.7 | -53% |
| Won a trainer battle | 102 / 320,659 / 10.3 | 61 / 167,885 / 6.4 | -40% |
| Reached VIRIDIAN CITY | not reached | 91 / 258,306 / 9.9 | – |
| Received OAK's PARCEL | not reached | 159 / 506,583 / 18.6 | – |
| Delivered OAK's PARCEL | not reached | 185 / 608,815 / 22.9 | – |
| Received the POKéDEX | not reached | 190 / 633,466 / 23.4 | – |

## All metrics

| Metric | RUN010 | RUN011 |
|---|---|---|
| ladder reached | 2 | 6 |
| furthest | Won a trainer battle | Received the POKéDEX |
| milestones reached | 3 | 7 |
| sessions | 2 | 1 |
| decisions | 1,057 | 867 |
| model calls | 555 | 400 |
| plan calls | 130 | 101 |
| choose calls | 425 | 299 |
| prompt tokens | 2,043,977 | 1,486,289 |
| completion tokens | 79,504 | 45,047 |
| cost usd | 0 | 0 |
| wall hours | 1.15 | 0.88 |
| game hours | 0.42 | 0.42 |
| steps | 1,649 | 2,048 |
| calls per ladder milestone | 277.5 | 66.7 |
| tokens per call | 3,826 | 3,828 |
| decisions per call | 1.9 | 2.17 |
| steps per call | 2.97 | 5.12 |
| seconds per call | 7.5 | 8 |
| invalid reply rate | 0.027 | 0.015 |
| fallback answers | 54 | 127 |
| model errors | 0 | 0 |
| plan moves direct | 0 | 99 |
| stuck reviews | 13 | 6 |
| goals parked | 1 | 1 |
| options withheld | 237 | 28 |
| actions completed share | 0.746 | 0.694 |
| battles | – | won 11 |
| party | – | SQUIRTLE L8 |
| maps known | – | 13 |

Models: RUN010: choose: inclusionai/ling-3.2-flash:free; plan: nvidia/nemotron-3-ultra-550b-a55b:free. RUN011: choose: inclusionai/ling-3.2-flash:free; plan: particle-ai/particle-1:free.  
Code: RUN010: 0166cbe, bcde27b. RUN011: 28f8026.
