# AGENTS.md

Pygame animation of a 3D ASCII Christmas tree. No package manifest, tests, linter, or CI.

## Files

- `tree.py` — entrypoint (`main()`): 3D model, timeline, rendering loop, input, greeting.
- `ornaments.py` — ornament/topper/gift sprites (`make_all`, `topper`, `make_gifts`).
- `art.py` — sleigh sprite (`make_sleigh`). Its `make_star` and `make_gift` are unused; topper and gifts come from `ornaments.py`.
- `greeting.png` — legacy mask from the old image-based greeting; no longer loaded. The greeting is now generated procedurally in `Scene.make_greeting()` from `GREETING` (`"MERRY CHRISTMAS"`) and `NAME`, rendered as `#%@*` glyphs in `CHRISTMAS` colors (red/green/gold) and faded in from `t >= 20`.

## Run & verify

- `python tree.py` (cwd-independent, but `art.py` and `ornaments.py` must sit next to `tree.py`).
- Docstring says `pip install pygame-ce`; this machine has upstream `pygame 2.6.1` installed and the script runs on it.
- No tests. Headless smoke run: `$env:SDL_VIDEODRIVER="dummy"; python tree.py`, then kill the process — it loops until quit. Verify visual/timed changes in a real window.
- Keys: `SPACE` pause, `R` replay (`t = 0`), `S` skip (`t = 23`), `ESC` quit, plus `pygame.QUIT`.

## Architecture & conventions

- `Scene.__init__` precomputes everything (model, sky, ground, stars, snow, glows, sprites, gifts, star cells, greeting). Put new assets/setup there, not in `draw()`.
- `Scene.draw(screen, t)` is a function of elapsed seconds `t`; every timed effect keys off `t` (tree builds 0–14 s, star 14–16 s, gifts from 15.5 s, sleigh from 19 s every 12 s, greeting 20–22 s). Key new effects off `t` so pause/replay/skip work. `S` hard-codes `t = 23.0` — raise it if you add events after that.
- `main()` draws to an offscreen `canvas` at fixed `WIDTH x HEIGHT` (600x900) and only scales into `window` when the monitor is shorter than `HEIGHT`. Draw on `canvas` in canvas coordinates; don't target `window` directly.
- `Scene.draw` collects `(depth, image, pos, flags)` items, sorts far→near (`rz` larger = farther), then calls `screen.blits(...)` once. Append new sprites to `items` with their depth instead of blitting immediately.
- `build_model()` returns `(x, y, z, kind, char, color, appear_time)`; `y` runs downward from the tree tip, and points with `t < appear_time` are hidden. Ornament names passed to `hang(...)` must be keys of `ornaments.make_all()`.
- Avoid per-frame font/scaling work: use the caches `Scene.glyph(char, color, shade)` and `Scene.ornament(name, shade)` (`shade` is `0..SHADES-1`, driving brightness). Only the HUD status line renders per frame.
- `ornaments.py` paints sprites on a 3x4-pixel character grid (`CW`, `CH`); `art.py` composes larger sprites via `_Canvas` (`put`/`polygon`/`ellipse`/`line`). `_Canvas` seeds its RNG from sprite size for repeatable texture; ornament glyph choice is unseeded.
- Tunables live in the constants at the top of `tree.py` (`NAME`, `GREETING`, size, `SPIN`, counts, `TIERS`, camera, `TILT`, `SHADES`, palette); `BASE_Y = TOP_Y + TREE_H` is derived. Timing literals and per-group ornament counts are inline in `build_model()` / `Scene`.
