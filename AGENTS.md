# AGENTS.md

Single-file Pygame script: `tree.py` renders an ASCII Christmas tree over a starfield.

## Run

- `python tree.py` — entrypoint is `main()` under `if __name__ == "__main__"`.
- Dependency: `pygame` (installed manually into the system Python 3.13; no `requirements.txt`, `pyproject.toml`, or lockfile exists).
- Environment gotcha: `pip` crashes on this machine because `pyreadline 2.1` in site-packages uses `collections.Callable` (removed in Python 3.10+). Run pip with an empty `readline.py` stub first on `PYTHONPATH` (e.g. a temp dir), or uninstall `pyreadline`.
- No tests, linter, formatter, or build steps are configured.

## Code conventions

- All tunables are module-level constants at the top of `tree.py` (`WIDTH`, `HEIGHT`, `FPS`, colors, `CHARS`, `ROWS`, `GAP_X`, `GAP_Y`, `TOP`). Change look/feel there, not inline in `main()`.
- **Pre-render, don't re-render per frame.** `font.render(...)` is intentionally called once before the loop (`leaves`, `dot`); every frame only calls `screen.blit(...)`. Do not move `font.render` into the draw loop.
- **Randomness only at startup.** Star positions and each leaf's character are chosen once before the loop so nothing jumps/flickers between frames. Keep `random.*` calls out of the frame loop.
- Tree layout is generated from `ROWS` / `GAP_X` / `GAP_Y` / `TOP` and centered on `WIDTH // 2`; changing them changes tree size and may overflow the window.
- Event loop currently only handles `pygame.QUIT`; there is no ESC-to-quit or other input handling.
- Window caption and docstring both label this `"Step 1"`, indicating a tutorial/incremental project; keep changes scoped unless asked to advance steps.
