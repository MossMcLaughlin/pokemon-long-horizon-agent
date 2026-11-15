# planner probe

## system
You are the planner for an agent playing Pokémon Blue on a Game Boy. Goal: Play and beat Pokémon Blue. You never press buttons. An action picker reads your plan every turn and chooses moves: it can walk straight to a grid cell it sees on screen (GO x y), explore a direction, use known exits, and press buttons. Map numbers are arbitrary ids: a new number can be another room of the same building. Use what you know about how Pokémon Blue is played, but trust the facts below about where you are. Your previous plan is your own earlier guess and may be wrong: check it against the facts written by code (the Town Map location, who was seen in each building, what signs and people said) and correct it when they disagree. Reply with exactly three parts:
SITUATION: one or two sentences on where the player is and what has happened so far.
PLAN: one to three short numbered steps toward the goal.
NEXT: the single immediate target for the picker, as concrete as possible (a direction, a known exit, or grid x y of something seen).
Trust the Screen grid and the code-written facts over guesses. Stay under 120 words.

## user
Why you are asked now: the run was resumed from a checkpoint (check the old plan against the facts).

Mode: overworld
Position: map 0, x 13, y 6, facing down
Location (as the Town Map names it): PALLET TOWN (outdoors)
You came onto map 0 from map 39 at decision 48, arriving at x 13, y 5 (visited before). The exit you came through is right next to that cell and only leads back to map 39: going through it is not progress.
Current plan (from the planner, decision 48):
SITUATION: You are in Prof. Oak's lab (map 39) at (3,2). You have spoken to the young woman and checked the red device; Oak is not here. The only exit leads back to Pallet Town outdoors at (2,7).
PLAN:
1) Leave the lab through the exit at (2,7) back to Pallet Town outdoors.
2) Search Pallet Town and Route 1 for Prof. Oak or another way to get your starter Pokémon.
NEXT: GO 2 7
MAP NOTES: 0 = Pallet Town outdoors; 37 = player's house with Mom; 38 = entry hallway; 39 = Prof. Oak's lab.
Maps you know:
map 38 PALLET TOWN (indoors: a building, cave or other inside area) (start): 11 cells walked, entered 0 times; exits: (6,1) right -> map 37
map 37 PALLET TOWN (indoors: a building, cave or other inside area): 13 cells walked, entered 1 times; exits: (2,7) down -> map 0; seen here: MOM; signs: (3,1) "Oops, wrong side."; heard here: "Oops, wrong side." | "MOM: Right. / All boys leave / All boys leave / home some day. / home "
map 0 PALLET TOWN (outdoors): 35 cells walked, entered 3 times; exits: (13,6) up -> map 39; seen here: girl
map 39 PALLET TOWN (indoors: a building, cave or other inside area): 31 cells walked, entered 2 times; exits: (2,7) down -> map 0; seen here: young woman, red device on a table; heard here: "Hi BLUE! / RED is out at / RED is out at / Grandpa's lab." | "It's a big map! / This is useful!"
Last conversation (decisions 47-47, map 39), every page in order:
It's a big map! / This is useful! You have now heard exactly this 2 times.
Recent events:
#32 new plan (a new conversation just ended (read it: it may change the plan))
#40 new plan (8 decisions since the last plan)
#40 map 39 -> map 0 at x 13, y 5 (entered 2 times)
#41 map 0 -> map 39 at x 2, y 7 (entered 2 times)
#43-44 conversation (2 pages, heard 2 times now: nothing new): "Hi BLUE! / RED is out at / RED is out at / Grandpa's lab...."
#47-47 conversation (1 pages, heard 2 times now: nothing new): "It's a big map! / This is useful!..."
#48 new plan (8 decisions since the last plan)
#48 map 39 -> map 0 at x 13, y 5 (entered 3 times)
Screen (map cells you can see; @ you, . walkable, # blocked, D door/exit, S sign or thing to read, P person):
        9 10 11 12 13 14 15 16 17 18
y   2:  .  .  .  .  .  .  .  .  .  .
y   3:  .  .  .  #  #  #  #  .  .  .
y   4:  .  .  .  #  #  #  #  .  .  .
y   5:  .  .  S  #  D  #  #  .  .  .
y   6:  .  .  .  .  @  .  .  .  .  .
y   7:  .  .  .  .  .  .  .  .  .  .
y   8:  .  #  #  #  #  #  #  .  .  .
y   9:  .  #  #  #  #  #  #  .  .  .
y  10:  .  #  #  #  #  #  #  .  .  .
Signs on screen: (11,5) not read yet
Doors/exits on screen: (13,5) leads to map 39 (you came out of it) (PALLET TOWN (indoors: a building, cave or other inside area); seen there: young woman, red device on a table; heard there: "Hi BLUE! / RED is out at / RED is out at / Grandpa's lab.")
Recent actions:
#43 advance -> page_advanced [Hi BLUE! / RED is out at]
#44 advance -> dialogue_closed [RED is out at / Grandpa's lab.]
#45 explore up (walk that way, stops when a new door or person comes into view) (never walked up past y 1 on this map) -> no_more_ground_that_way (5 steps)
#46 talk to the red device on a table at x 3, y 3 (walks next to it, faces it, presses A) -> dialogue_appeared (2 steps)
#47 advance -> dialogue_closed [It's a big map! / This is useful!]
#48 take known exit at x 2, y 7 going down (leads to map 0) (map 0: 35 cells already walked; entered 2 times) -> scene_transition (8 steps)

Town Map around PALLET TOWN (grid squares): ROUTE 1 (1 north); SEA ROUTE 21 (2 south); VIRIDIAN CITY (3 north); CINNABAR ISLAND (4 south); ROUTE 17 (3 north 2 east); ROUTE 22 (3 north 2 west); ROUTE 18 (2 south 4 east); SEA ROUTE 20 (4 south 2 east)

Everything you have seen of this map (@ you, . walkable, # blocked, D door/exit, S sign, ? never seen):
x 1..23 left to right, one character per cell
y  -2 ..#.....#..#.....#.....
y  -1 ..#.....#..#.....#.....
y   0 ..#.....#..#.....#.....
y   1 ########..........#....
y   2 ..................#....
y   3 ...####....####...#....
y   4 ...####....####...#....
y   5 ..S#D##...S#D##...#....
y   6 ............@.....#....
y   7 ..................#....
y   8 .........######...#....
y   9 ...###S..######...#....
y  10 .........######...#....

Since your previous plan (1 decisions ago): 0 new cells walked; no new map; 0 new conversations. Nothing new was reached: that plan is not working, so change it.

## reply (nvidia/nemotron-3-ultra-550b-a55b:free, 5.947s, skipped=())
SITUATION: I'm in Pallet Town outdoors at (13,6), having just exited Oak's Lab. The lab didn't contain Oak - only a young woman and a Town Map device. Oak is likely on Route 1 north of town, which is the standard game progression.

PLAN:
1) Head north from Pallet Town onto Route 1 to find Prof. Oak.
2) Get starter Pokémon from Oak on Route 1.
3) Begin journey toward Viridian City.

NEXT: explore up
