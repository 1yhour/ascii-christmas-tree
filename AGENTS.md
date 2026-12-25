# AGENTS.md

Pygame animation of a 3D ASCII Christmas tree. No package manifest, tests, linter, or CI.

## Files

- `tree.py` — entrypoint (`main()`): 3D model (`build_model`), timeline, rendering loop, input, greeting.
- `ornaments.py` — ornament/topper/gift sprites (`make_all`, `topper`, `make_gifts`), plus `Reveal` (bottom-up build animation) and `paint`/`cells` helpers.
- `art.py` — sleigh sprite (`make_sleigh`). Its `make_star` and `make_gift` are unused; topper and gifts come from `ornaments.py`.
- `greeting_data.py` — `ROWS`: a 140x21 grid of `#` / `.` marks spelling `MERRY CHRISTMAS` (keep every row the same width). `Scene.make_greeting()` turns it into red/green letters with a snow-white top edge and `* from NAME *` in gold underneath.
- `greeting.png` — legacy mask from the old image-based greeting; unused.
- `preview/` — before/after comparison renders: tree geometry (`comparison.png`, `before_tree.png`, `after_tree.png`, `after_full.png`) and lighting (`lighting_before.png`, `lighting_after.png`, `lighting_after_full.png`, `lighting_comparison.png`, `lighting_zoom_comparison.png`, `lighting_t24_comparison.png`); not needed to run.

## Run & verify

- `python tree.py` (cwd-independent, but `art.py`, `ornaments.py`, `greeting_data.py` must sit next to `tree.py`).
- Docstring says `pip install pygame-ce`; this machine has upstream `pygame 2.6.1` installed and the script runs on it.
- No tests. Headless smoke run: `$env:SDL_VIDEODRIVER="dummy"; python tree.py`, then kill the process — it loops until quit. Verify visual/timed changes in a real window.
- Keys: `SPACE` pause, `R` replay (`t = 0`), `S` skip (`t = 25`), `ESC` quit, plus `pygame.QUIT`.
- Canvas is fixed 900x900 at 30 FPS; the window only shrinks if the monitor is shorter than `HEIGHT`.

## Architecture & conventions

- `Scene.__init__` precomputes everything (model, sky, ground + baked ground shadow, stars, snow, glow sprites, sprites, gifts, star cells, greeting, lighting metadata in `boot_lights()`). Put new assets/setup there, not in `draw()`.
- Tree geometry is deterministic: `build_model()` uses its own `random.Random(SEED)` (SEED=1225), never the global `random`. Keep it that way so the tree is identical every run; global randomness is only for stars/snow/ground texture.
- `build_model()` returns 8-tuples `(x, y, z, kind, char, color, appear_time, size)`; `y` runs downward from the tree tip and points with `t < appear_time` are hidden.
  - `kind` is `"leaf"`, `"orn"` or `"light"`; ornament names passed to `hang(...)` must be keys of `ornaments.make_all()`.
  - `size` indexes `Scene.fonts` (0 = 7 px, 1 = 11 px, 2 = 14 px), with center offsets in `Scene.offsets`. Ornaments/lights use 1.
  - Foliage: one whorl of `shoots` per tier (`k=0` top, `TIERS-1` base), each a curved main branch plus 1–3 side twigs. Shoots are `(r0, az, reach, bend, y0, droop, sag, weight)`; `shoot_point()` evaluates the curve. Leaves are sampled by `rng.choices(shoots, weights=..., k=LEAVES)` so exactly `LEAVES` foliage leaves are created, scattered around their shoot with `size`/char/color variety.
  - Shape functions: `envelope(h, angle)` = radius profile (`h**1.08`, layered sawtooth `(h*TIERS)%1`) times `lobe(angle, h)` (fixed ±12% asymmetry). `on_tree(h, angle, depth)` places ornaments/lights on that surface — keep them consistent if you change the envelope.
- `Scene.draw(screen, t)` is a function of elapsed seconds `t`; every timed effect keys off `t` (tree builds 0–~4 s, ornaments 6–13.8 s, lights 9–14 s, star 14–15.8 s + glow 15.6–16.2 s, gifts from 16.0 s, greeting text 20–22.8 s, name 22.8–23.5 s, sleigh from 23.5 s every 12 s). Key new effects off `t` so pause/replay/skip work. `S` hard-codes `t = 25.0` — raise it if you add events after that.
- `Scene.draw` collects `(depth, image, pos, flags)` items, sorts far→near (`rz` larger = farther), then calls `screen.blits(...)` once. Append new sprites to `items` with their depth instead of blitting immediately.
- Lighting system (all setup in `Scene.boot_lights()`, called at the end of `__init__`):
  - `BULBS` is 3 tones: warm white, golden, subtle cool white. `build_model()` keeps the original `LIGHTS=200` loop and RNG call order (`rng.choice("@o*")`, `rng.choice(BULBS)`), so tree and bulb positions stay deterministic. `boot_lights()` maps `color` to a tone index with `BULBS.index(color)` (tones must stay unique) and generates per-bulb metadata with a separate `random.Random(SEED + 1)`: base brightness 0.70–1.0, two slow flicker phase/speed pairs (`1.10 + 0.10*sin(sp1*t+ph1) + 0.04*sin(sp2*t+ph2)`), so bulbs pulse subtly and never switch off.
  - Two additive glow layers per tone and `GLOW_LEVELS=8` brightness steps: `self.glow_core` radius 5 hot-white center (`strength 0.92*f`) and `self.glow_halo` radius 22 soft tone-colored halo (`strength 0.26*f`), made with `make_glow(radius, color, falloff, strength)`. In `draw()` the halo is queued at `rz + 0.02` (behind), the bulb glyph at `rz`, and the core at `rz - 0.02` (in front) with `pygame.BLEND_RGB_ADD`, so normal depth sorting still lets nearer branches/ornaments/gifts occlude glows.
  - Lighting pre-pass at the top of `draw()` computes per-visible-bulb `bright`, glow level, and writes `light_state[model_idx]`. Front-facing bulbs glow stronger (`0.40 + 0.60*front`). It also accumulates `illum[leaf_idx]` from `self.light_leaves` (at most `LIGHT_NEIGHBORS=20` closest foliage leaves within 46 px in 3D, weight `(1-d/46)^2`, precomputed in model space so illumination rotates with the tree). Leaves then use `shade = int(front * self.shadow[idx] * (SHADES-1) + 0.5)`; if `illum > 0.05` and `color` is `GREEN`/`DARK_GREEN`/`FROST`, pick level 1/2/3 (`<0.20`, `<0.45`, else), swap to `self.lit_color[(color, lvl)]` (`lit_tint` blends toward warm `(255,238,205)` by 0.22/0.42/0.60), and boost `shade` by `lvl` (capped at `SHADES-1`). Lit glyph variants are pre-rendered in `boot_lights()` to avoid first-frame spikes.
  - Realistic shadows are static/baked (no per-frame cost): `self.shadow` (index-aligned with `self.model`, default 1.0, only foliage tuned to 0.50–1.00) darkens leaves under a branch shelf (`saw=(h*TIERS)%1`, factor ramps over `saw/0.45`) and deeper inside the crown (`depth` from `hypot(x,z)/envelope`); `make_ground()` bakes a soft snow shadow ellipse onto the ground (built small, upscaled with `smoothscale`; center `BASE_Y+64`, 700×170). If foliage colors or tier geometry change, keep `boot_lights()` palette checks / shadow formula in sync.
  - Measured on pygame 2.6.1 dummy driver: `Scene()` init ~0.43–0.48 s (mostly pre-warming ~1300 glyphs; neighbor search and 48 glow sprites are one-time), draw ~16–19 ms/frame, comfortably inside the 33 ms frame budget at 30 FPS. Avoid per-frame `font.render`, `smoothscale`, or glow generation for bulbs/leaves; use the precomputed structures and `glyph()` cache.
- Avoid per-frame font/scaling work: use the caches `Scene.glyph(char, color, shade, size)` and `Scene.ornament(name, shade)` (`shade` is `0..SHADES-1`, driving brightness). Only the HUD status line renders per frame.
- `Scene.greeting` is a pair of `ornaments.Reveal` layers; update them with `progress(t, start, end)` (0..1) and blit `.surface`.
- `ornaments.py` paints sprites on a 3x4-pixel character grid (`CW`, `CH`); `art.py` composes larger sprites via `_Canvas` (`put`/`polygon`/`ellipse`/`line`). `_Canvas` seeds its RNG from sprite size for repeatable texture; ornament glyph choice is unseeded.
- Tunables live in the constants at the top of `tree.py` (`NAME`, size, `SEED`, `SPIN`, counts, `TIERS`, camera, `TILT`, `SHADES`, palette); `BASE_Y = TOP_Y + TREE_H` is derived. Ornament/lights counts and timing literals are inline in `build_model()` / `Scene.draw()`.
