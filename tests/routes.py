"""Scripted test routes built from controller actions. Test-only; never given to the agent."""

from pokemon_agent.controller import advance_one_page, step
from pokemon_agent.environment import observe

TO_MOM = ["right"] * 3 + ["up"] * 6 + ["right"] * 3 + ["down"] * 4 + ["left"] * 2
MOM_TO_GRASS = ["down"] * 4 + ["left"] * 4 + ["down"] * 2 + ["right"] * 6 + ["up"] * 7
LAB_TO_CHARMANDER = ["down", "down", "right", "right", "up"]


def walk(r, route):
    res = None
    for d in route:
        res = step(r, d, epoch=r.epoch)
        if res.reason == "input_ignored":  # after a warp; see D-010
            res = step(r, d, epoch=r.epoch)
    return res


def wait_mode(r, leave=("overworld", "transition"), max_frames=300):
    for _ in range(max_frames):
        obs = observe(r)
        if obs.mode not in leave:
            return obs
        r.wait(1)
    return observe(r)


def run_cutscene(r, max_frames=8000, quiet_frames=300):
    """Advance dialogue pages and wait through scripted motion until nothing moves."""
    start, results, quiet = r.frame_count, [], 0
    while r.frame_count - start < max_frames and quiet < quiet_frames:
        obs = observe(r)
        if obs.mode == "dialogue":
            results.append(advance_one_page(r, epoch=r.epoch))
            quiet = 0
        else:
            assert obs.mode in ("overworld", "transition"), obs.mode
            before = (obs.nav.map_id, obs.nav.x, obs.nav.y)
            r.wait(10)
            after = observe(r).nav
            quiet = quiet + 10 if (after.map_id, after.x, after.y) == before else 0
    return results, quiet >= quiet_frames


def advance_until_not_dialogue(r, max_pages=20):
    results = []
    for _ in range(max_pages):  # safety cap, not an expected page count
        if observe(r).mode != "dialogue":
            break
        results.append(advance_one_page(r, epoch=r.epoch))
    return results
