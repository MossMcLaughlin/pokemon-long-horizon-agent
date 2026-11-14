# Decisions and deviations log

Append one entry per engineering decision that deviates from or fills a gap in the design. Newest at the bottom. Keep entries to 3–5 lines.

Format:
```
## D-001 YYYY-MM-DD <short title>
What: ...
Why: ...
Impact / rollback: ...
```

## D-001 2026-11-14 Add Pillow as a runtime dependency
What: `uv add pillow` (13.0.0) alongside PyBoy 2.9.0.
Why: PyBoy's `screen.image` and screenshot plugins require Pillow; screenshots are needed for smoke checks and later run artifacts.
Impact / rollback: small, standard dependency; remove if screenshots move to raw `screen.ndarray` only.

## D-002 2026-11-14 Smoke boot ticks 1500 frames, not ~300
What: `scripts/smoke_boot.py` ticks 1500 frames with no input.
Why: at 300 frames the screen is still the copyright page; the title screen appears by ~1500 (verified with a 300-frame contact sheet).
Impact / rollback: smoke script only; not an agent action, so no budget implications.
