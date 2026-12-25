"""3D animated ASCII Christmas tree.

Run:   python tree.py
Keys:  SPACE pause   R replay   S skip the build-up   ESC quit
Needs: pip install pygame-ce
Files needed in the same folder: art.py, ornaments.py, greeting_data.py
"""
import math
import random
import pygame

import art
import greeting_data
import ornaments

# ---------------- settings you can change ----------------
NAME = "1yhour"
WIDTH, HEIGHT = 900, 900
FPS = 30
SEED = 1225             # fixed seed -> the same tree geometry every run
SPIN = 0.5             # radians per second
LEAVES = 5000
LIGHTS = 200
TIERS = 11               # layers of branches
TREE_H = 500            # pixels
RADIUS = 215
TOP_Y = 170             # screen y of the tree tip
BASE_Y = TOP_Y + TREE_H
CAMERA = 900            # smaller = stronger perspective
TILT = 0.16             # how much we look down on the tree
SHADES = 6

GREEN = (80, 205, 105)
DARK_GREEN = (50, 160, 85)
SNOW = (215, 228, 240)
FROST = (165, 215, 185)
BROWN = (170, 105, 55)
GOLD = (255, 205, 80)
RED = (235, 65, 65)
BULBS = [(255, 226, 182),   # warm white
         (255, 186, 84),    # golden
         (204, 224, 252)]   # subtle cool white
GLOW_LEVELS = 8            # pre-rendered brightness steps for the glow layers
LIGHT_NEIGHBORS = 20       # closest leaves lit by each bulb

# depth-aware foliage shading
LEAF_TONES = (
    (36, 112, 76),     # deep pine
    (46, 140, 84),     # forest
    (58, 166, 92),     # pine green
    (76, 194, 102),    # leaf green
    (98, 206, 114),    # fresh green
    (126, 204, 118),   # sunlit yellow-green
    (166, 216, 186),   # frost accent
)
LEAF_FAMILY = {
    DARK_GREEN: ((0, 0.34), (1, 0.38), (2, 0.28)),
    GREEN: ((2, 0.10), (3, 0.32), (4, 0.34), (5, 0.24)),
    FROST: ((6, 1.0),),
}
LEAF_LEVELS = 7
LEAF_BRIGHT_MIN = 0.58
LEAF_BRIGHT_MAX = 1.06
LEAF_LEVEL_STEP = (LEAF_LEVELS - 1) / (LEAF_BRIGHT_MAX - LEAF_BRIGHT_MIN)
LEAF_FACTORS = tuple(LEAF_BRIGHT_MIN + (LEAF_BRIGHT_MAX - LEAF_BRIGHT_MIN)
                     * i / (LEAF_LEVELS - 1) for i in range(LEAF_LEVELS))
LEAF_WARM = (255, 238, 205)
LEAF_LIT_WARM = (0.0, 0.20, 0.36, 0.52)
LEAF_NORMAL_UP = -0.30
# unit-ish vector pointing from the tree toward the key light
# (camera space: -x left, -y up, -z toward viewer)
KEY_LIGHT = (-0.522, -0.623, -0.583)
AO_RADIUS = 26.0


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def progress(t, start, end):
    """0 before start, 1 after end, smooth in between."""
    return clamp((t - start) / (end - start))


# ---------------- the 3D model ----------------
def lobe(angle, h):
    """Fixed, smooth asymmetry: no two sides of the crown look the same."""
    return (1.0
            + 0.060 * math.cos(angle - 0.7 + 1.1 * h)
            + 0.040 * math.cos(2 * angle + 1.9 - 0.6 * h)
            + 0.020 * math.cos(3 * angle - 0.4 + 2.0 * h))


def envelope(h, angle=0.0):
    """Radius of the tree at h (0 = tip, 1 = base), layered and uneven."""
    saw = (h * TIERS) % 1.0
    # slightly concave profile: full lower tiers, shorter upper tiers
    return RADIUS * (h ** 1.08) * (0.70 + 0.30 * saw) * lobe(angle, h)


def on_tree(h, angle, depth=1.0):
    r = envelope(h, angle) * depth
    return r * math.cos(angle), TREE_H * h, r * math.sin(angle)


def shoot_point(shoot, u):
    """Point on a curved branch. u = 0 at its base, u = 1 at its tip."""
    r0, az, reach, bend, y0, droop, sag, _ = shoot
    r = r0 + reach * u
    a = az + bend * u * u
    return r * math.cos(a), y0 + droop * (u ** sag), r * math.sin(a)


def build_model():
    """Return a list of points: (x, y, z, kind, char, color, appear_time, size).

    y is measured downward from the tip. A private seeded RNG keeps the tree
    identical on every run, and this runs once at startup (never per frame).
    """
    rng = random.Random(SEED)
    pts = []
    tau = 2 * math.pi

    # trunk, slightly tapered
    for _ in range(420):
        y = rng.uniform(TREE_H * 0.12, TREE_H + 45)
        a = rng.uniform(0, tau)
        rad = 24 * (1.0 - 0.22 * y / (TREE_H + 45))
        pts.append((rad * math.cos(a), y, rad * math.sin(a), "leaf",
                    rng.choice("#%|"), BROWN,
                    2.0 * (1 - y / (TREE_H + 45)), 1))

    # curved branches + side twigs, one whorl per tier (0 = top, TIERS-1 = base)
    shoots = []     # (r0, az, reach, bend, y0, droop, sag, weight)

    for k in range(TIERS):
        down = (k + 0.5) / TIERS                     # 0 tip .. 1 base
        count = max(3, int(round(6 + 8 * down)))     # more branches lower down
        spin = rng.uniform(0, tau)
        tier_len = rng.uniform(0.88, 1.08)           # tier-to-tier variation
        for b in range(count):
            az = spin + (b + rng.uniform(-0.32, 0.32)) * tau / count
            h_tip = (k + rng.uniform(0.80, 0.98)) / TIERS
            full = RADIUS * (h_tip ** 1.08) * lobe(az, h_tip)
            length = full * tier_len * rng.uniform(0.72, 1.08)
            r0 = rng.uniform(5, 14)
            y0 = (k + rng.uniform(0.0, 0.12)) / TIERS * TREE_H + rng.uniform(-5, 5)
            y_end = h_tip * TREE_H + rng.uniform(-3, 3)
            bend = rng.uniform(-0.30, 0.30)          # sideways sweep (curvature)
            sag = rng.uniform(1.5, 2.1)              # how late the branch droops
            shoot = (r0, az, max(6.0, length - r0), bend, y0,
                     y_end - y0, sag, length)
            shoots.append(shoot)

            # one to three shorter twigs branching off each main branch
            for _ in range(rng.randint(1, 3)):
                u0 = rng.uniform(0.28, 0.78)
                side = rng.choice((-1, 1))
                x0, yt, z0 = shoot_point(shoot, u0)
                rp = math.hypot(x0, z0)
                az_p = math.atan2(z0, x0)
                tlen = (length - rp) * rng.uniform(0.34, 0.62)
                if tlen < 6.0:
                    continue
                shoots.append((rp, az_p + side * rng.uniform(0.45, 0.85),
                               tlen, rng.uniform(-0.35, 0.35), yt,
                               rng.uniform(0.16, 0.40) * tlen + rng.uniform(2, 6),
                               rng.uniform(1.4, 2.0), tlen))

    # leaves: pick a branch with probability proportional to its length, then
    # place needles toward the tips with a little 3D scatter for volume
    picks = rng.choices(shoots, weights=[s[7] for s in shoots], k=LEAVES)
    for shoot in picks:
        r0, az, reach, bend, y0, droop, sag, _ = shoot
        u = 0.08 + 0.92 * (rng.random() ** 0.72)
        r = r0 + reach * u
        a = az + bend * u * u
        y = y0 + droop * (u ** sag)
        r += rng.uniform(-1.0, 1.0) * (2.5 + 5.0 * u)
        a += rng.uniform(-1.0, 1.0) * (2.5 + 4.0 * u) / max(r, 20.0)
        y += rng.uniform(-1.0, 1.0) * (2.5 + 3.0 * u) + rng.uniform(0, 3.0)
        x, z = r * math.cos(a), r * math.sin(a)
        h = clamp(y / TREE_H, 0.0, 1.0)

        q = rng.random()
        size = 0 if q < 0.28 else (2 if q > 0.80 else 1)
        if u > 0.78 and rng.random() < 0.55:
            char = rng.choice("**^^v/\\|")
        elif rng.random() < 0.30:
            char = rng.choice("/\\|")
        else:
            char = rng.choice("####%%%%*")
        if u < 0.5 and rng.random() < 0.45:
            color = DARK_GREEN
        elif u > 0.68 and rng.random() < 0.16:
            color = FROST
        else:
            color = rng.choice((GREEN, GREEN, DARK_GREEN, DARK_GREEN))
        grow = 0.4 + 3.4 * (1 - h) + rng.uniform(0, 0.3)
        pts.append((x, y, z, "leaf", char, color, grow, size))

        # snow resting on the upper side of the tier
        if (h * TIERS) % 1.0 > 0.80 and rng.random() < 0.14:
            pts.append((x, y - 4, z, "leaf", rng.choice("*.+"), SNOW,
                        rng.uniform(4.0, 6.0), 1))

    # ornaments, spread evenly with the golden angle
    def hang(names, count, low, high, start, offset, out=1.07):
        for i in range(count):
            h = low + (high - low) * (i + 0.5) / count
            x, y, z = on_tree(h, i * 2.39996 + offset, out)
            pts.append((x, y, z, "orn", names[i % len(names)], None,
                        start + 2.0 * i / count, 1))

    hang(("ribbon", "ribbon2"), 24, 0.14, 0.96, 6.0, 0.0, 1.02)
    hang(("white", "blue", "porcelain"), 18, 0.20, 0.94, 8.0, 1.1)
    hang(("red",), 16, 0.16, 0.95, 8.8, 2.3)
    hang(("flake",), 14, 0.18, 0.92, 9.6, 3.4)
    hang(("star",), 11, 0.20, 0.90, 10.4, 4.5)
    hang(("berry",), 20, 0.08, 0.97, 11.0, 5.3)
    hang(("bird", "bird2"), 10, 0.15, 0.88, 11.8, 0.6, 1.12)

    # lights
    for i in range(LIGHTS):
        h = math.sqrt(rng.uniform(0.02, 0.98))
        x, y, z = on_tree(h, rng.uniform(0, tau), 1.03)
        pts.append((x, y, z, "light", rng.choice("@o*"),
                    rng.choice(BULBS), 9.0 + 5.0 * i / LIGHTS, 1))
    return pts


# ---------------- drawing helpers ----------------
def make_glow(radius, color, falloff=1.6, strength=0.55):
    """A soft round light, to be added on top of the picture."""
    surf = pygame.Surface((radius * 2, radius * 2))
    for r in range(radius, 0, -1):
        k = (1 - r / radius) ** falloff * strength
        pygame.draw.circle(surf, [int(c * k) for c in color],
                           (radius, radius), r)
    return surf


def blend(color, target, k):
    """Mix color toward target: k=0 keeps color, k=1 gives target."""
    return tuple(int(c + (t - c) * k) for c, t in zip(color, target))


class Scene:
    def __init__(self):
        family = "consolas,menlo,dejavusansmono,couriernew"
        self.font = pygame.font.SysFont(family, 11, bold=True)
        self.big = pygame.font.SysFont(family, 16, bold=True)
        # leaf glyph sizes: small, normal, large
        self.fonts = {0: pygame.font.SysFont(family, 7, bold=True),
                      1: self.font,
                      2: pygame.font.SysFont(family, 14, bold=True)}
        self.offsets = {}
        for size, font in self.fonts.items():
            w, h = font.size("M")
            self.offsets[size] = (w / 2.0, h / 2.0)
        self.cache = {}
        self.model = build_model()
        self.sky = self.make_sky()
        self.ground = self.make_ground()
        self.stars = [(random.randrange(WIDTH), random.randrange(HEIGHT - 150),
                       random.choice(".....+*"), random.uniform(0, 6.3))
                      for _ in range(260)]
        self.flakes = [(random.randrange(WIDTH), random.randrange(HEIGHT),
                        random.uniform(20, 60), random.uniform(0, 6.3),
                        random.choice("..*+")) for _ in range(120)]
        self.star_glow = make_glow(95, GOLD)
        small = self.fonts[0]
        self.sprites = ornaments.make_all(small)
        self.shaded = {}
        self.sleigh = art.make_sleigh(self.font)
        self.gifts = ornaments.make_gifts(small)

        self.star = ornaments.Reveal((116, 116), ornaments.topper(small))
        self.greeting = self.make_greeting()
        self.boot_foliage()
        self.boot_lights()

    def glyph(self, char, color, shade=SHADES - 1, size=1):
        """Render each (char, color, shade, size) once, then reuse it."""
        key = (char, color, shade, size)
        if key not in self.cache:
            k = 0.30 + 0.70 * shade / (SHADES - 1)
            self.cache[key] = self.fonts[size].render(
                char, True, [int(c * k) for c in color])
        return self.cache[key]

    def make_sky(self):
        sky = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            k = y / HEIGHT
            pygame.draw.line(sky, (int(6 + 12 * k), int(9 + 14 * k),
                                   int(24 + 24 * k)), (0, y), (WIDTH, y))
        return sky

    def make_ground(self):
        ground = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for y in range(BASE_Y - 20, HEIGHT, 9):
            for x in range(0, WIDTH, 8):
                ground.blit(self.glyph(random.choice("--=="), (110, 125, 165),
                                       random.randrange(1, 4)), (x, y))
        # soft shadow cast by the tree onto the snow
        spot = pygame.Surface((64, 24), pygame.SRCALPHA)
        for py in range(24):
            for px in range(64):
                d = ((px - 31.5) / 31.5) ** 2 + ((py - 11.5) / 11.5) ** 2
                if d < 1.0:
                    spot.set_at((px, py),
                                (4, 6, 14, int(120 * (1.0 - d) ** 1.6)))
        shadow = pygame.transform.smoothscale(spot, (700, 170))
        ground.blit(shadow,
                    shadow.get_rect(center=(WIDTH // 2, BASE_Y + 64)))
        return ground

    def make_greeting(self):
        """Red letters with snow on top, then your name in gold."""
        rows = greeting_data.ROWS
        width = len(rows[0]) * 4
        parts = []
        for j, row in enumerate(rows):
            for i, mark in enumerate(row):
                if mark != "#":
                    continue
                snowy = j < 9 and (j == 0 or rows[j - 1][i] != "#")
                color = SNOW if snowy else (RED if j < 14 else GREEN)
                parts.append((i * 4 - 1, j * 4,
                              self.glyph(random.choice("#%@*"), color)))
        text = ornaments.Reveal((width, len(rows) * 4 + 8), parts)

        parts = []      # the name is a second layer, built after the text
        name = f"*  from {NAME}  *"
        step = self.big.size("m")[0]
        x = (width - step * len(name)) // 2
        for i, char in enumerate(name):
            color = GREEN if char == "*" else GOLD
            parts.append((x + i * step, 0,
                          self.big.render(char, True, color)))
        return text, ornaments.Reveal((width, 22), parts)

    def ornament(self, name, shade):
        key = (name, shade)
        if key not in self.shaded:
            img = pygame.transform.smoothscale_by(self.sprites[name], 1.3)
            k = int(255 * (0.55 + 0.45 * shade / (SHADES - 1)))
            img.fill((k, k, k, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.shaded[key] = img
        return self.shaded[key]

    def boot_foliage(self):
        """Precompute depth shading data, natural greens and ambient occlusion."""
        rng = random.Random(SEED + 2)
        n_model = len(self.model)
        self.shadow = [1.0] * n_model
        self.leaf_data = [None] * n_model
        foliage = []             # (model index, x, y, z)
        prelim = []              # tone, inner, shelf, approximate normal

        for i, (x, y, z, kind, char, color, appear, size) in enumerate(self.model):
            family = LEAF_FAMILY.get(color)
            if kind != "leaf" or family is None:
                continue
            foliage.append((i, x, y, z))
            # pick one of several natural green tones for this leaf
            roll = rng.random()
            tone = family[-1][0]
            acc = 0.0
            for tone_idx, weight in family:
                acc += weight
                if roll <= acc:
                    tone = tone_idx
                    break
            # interior leaves are darker than the outer shell
            h = clamp(y / TREE_H, 0.0, 1.0)
            env = envelope(h, math.atan2(z, x))
            ratio = clamp(math.hypot(x, z) / env, 0.0, 1.2) if env > 1.0 else 0.0
            outer = clamp((ratio - 0.36) / 0.52)
            outer = outer * outer * (3.0 - 2.0 * outer)
            inner = 0.68 + 0.32 * outer
            # leaves tucked under the bough above catch less light
            saw = (h * TIERS) % 1.0
            shelf = 0.82 + 0.18 * clamp(saw / 0.45)
            # approximate needle normal: outward from the trunk, tilted up
            r = math.hypot(x, z)
            nx, nz = (x / r, z / r) if r > 1e-4 else (0.0, 0.0)
            inv = 1.0 / math.sqrt(nx * nx + LEAF_NORMAL_UP * LEAF_NORMAL_UP + nz * nz)
            nx *= inv
            ny = LEAF_NORMAL_UP * inv
            nz *= inv
            prelim.append((i, x, y, z, tone, inner, shelf, nx, ny, nz))

        # spatial grid for ambient occlusion + bulb-to-leaf lookup
        cell = AO_RADIUS
        grid = {}
        for i, x, y, z in foliage:
            key = (int(math.floor(x / cell)), int(math.floor(y / cell)),
                   int(math.floor(z / cell)))
            grid.setdefault(key, []).append((i, x, y, z))
        self.foliage_grid = grid
        self.foliage_cell = cell
        r2 = cell * cell

        key_y = KEY_LIGHT[1]
        for i, x, y, z, tone, inner, shelf, nx, ny, nz in prelim:
            cx = int(math.floor(x / cell))
            cy = int(math.floor(y / cell))
            cz = int(math.floor(z / cell))
            count = 0
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        pts = grid.get((cx + dx, cy + dy, cz + dz))
                        if pts is None:
                            continue
                        for _, lx, ly, lz in pts:
                            ddx = lx - x
                            ddy = ly - y
                            ddz = lz - z
                            if ddx * ddx + ddy * ddy + ddz * ddz <= r2:
                                count += 1
            count -= 1           # ignore the leaf itself
            # overlapping branches: denser neighborhoods get a little darker
            density = 0.80 + 0.20 * math.exp(-max(count, 0) / 34.0)
            occ = inner * shelf * density
            self.shadow[i] = occ
            self.leaf_data[i] = (tone * LEAF_LEVELS * 4, 0.68 * occ,
                                 nx, ny * key_y, nz)

        # pre-render the finite foliage palette:
        # [tone][brightness level][lit by nearby bulb 0..3]
        self.leaf_lit = []
        colors = set()
        for tone_color in LEAF_TONES:
            levels = []
            for factor in LEAF_FACTORS:
                rgb = tuple(min(255, int(c * factor + 0.5)) for c in tone_color)
                lit = [rgb]
                for q in (1, 2, 3):
                    boost = tuple(min(255, int(c * (1.0 + 0.09 * q)))
                                  for c in rgb)
                    lit.append(blend(boost, LEAF_WARM, LEAF_LIT_WARM[q]))
                levels.append(tuple(lit))
                colors.update(lit)
            self.leaf_lit.append(levels)

        # flat lookup table: [(tone * LEAF_LEVELS + level) * 4 + lit_level]
        self.leaf_colors = [c for tone_levels in self.leaf_lit
                            for shades in tone_levels for c in shades]
        leaf_chars = {self.model[i][4] for i, _, _, _ in foliage}
        for char in leaf_chars:
            for size in range(3):
                for color in colors:
                    self.glyph(char, color, SHADES - 1, size)

    def boot_lights(self):
        """Precompute light metadata, glow sprites and bulb-to-leaf lighting."""
        # per-light intensity and slow, slightly irregular flicker
        rng = random.Random(SEED + 1)
        tau = 2 * math.pi
        self.lights = []       # (model index, x, y, z, tone, base, ph1, sp1, ph2, sp2, appear)
        for i, (x, y, z, kind, char, color, appear, size) in enumerate(self.model):
            if kind != "light":
                continue
            self.lights.append((
                i, x, y, z, BULBS.index(color),
                rng.uniform(0.70, 1.0),          # base brightness
                rng.uniform(0.0, tau),           # main flicker phase
                rng.uniform(1.1, 2.4),           # main flicker speed (slow)
                rng.uniform(0.0, tau),           # secondary phase
                rng.uniform(0.5, 1.1),           # secondary speed
                appear))

        # two glow layers per tone and brightness level:
        # a small hot core and a larger, faint halo (both additive)
        self.glow_core = []
        self.glow_halo = []
        for color in BULBS:
            hot = blend(color, (255, 255, 255), 0.58)
            cores, halos = [], []
            for k in range(GLOW_LEVELS):
                f = (k + 1) / GLOW_LEVELS
                cores.append(make_glow(5, hot, 2.2, 0.92 * f))
                halos.append(make_glow(22, color, 2.0, 0.26 * f))
            self.glow_core.append(cores)
            self.glow_halo.append(halos)

        # closest foliage leaves to each bulb, queried through the shared grid
        reach = 46.0
        reach2 = reach * reach
        grid = self.foliage_grid
        cell = self.foliage_cell
        span = int(math.ceil(reach / cell))
        self.light_leaves = {}
        for i, x, y, z, tone, base, ph1, sp1, ph2, sp2, appear in self.lights:
            cx = int(math.floor(x / cell))
            cy = int(math.floor(y / cell))
            cz = int(math.floor(z / cell))
            close = []
            for dx in range(-span, span + 1):
                for dy in range(-span, span + 1):
                    for dz in range(-span, span + 1):
                        pts = grid.get((cx + dx, cy + dy, cz + dz))
                        if pts is None:
                            continue
                        for li, lx, ly, lz in pts:
                            ddx = lx - x
                            ddy = ly - y
                            ddz = lz - z
                            d2 = ddx * ddx + ddy * ddy + ddz * ddz
                            if d2 < reach2:
                                close.append((d2, li))
            close.sort()
            near = []
            for d2, li in close[:LIGHT_NEIGHBORS]:
                w = 1.0 - math.sqrt(d2) / reach
                near.append((li, w * w))
            self.light_leaves[i] = near

    def draw(self, screen, t):
        screen.blit(self.sky, (0, 0))
        for x, y, char, phase in self.stars:
            shade = int(2.5 + 2.4 * math.sin(t * 2 + phase))
            screen.blit(self.glyph(char, SNOW, shade), (x, y))
        screen.blit(self.ground, (0, 0))

        # rotate + project every visible point
        angle = t * SPIN
        ca, sa = math.cos(angle), math.sin(angle)
        items = []          # (depth, image, position, flags)

        # lighting pre-pass: per-bulb flicker, glow level and leaf light
        light_state = {}
        illum = [0.0] * len(self.model)
        for (idx, lx, ly, lz, tone, base, ph1, sp1,
             ph2, sp2, appear) in self.lights:
            if t < appear:
                continue
            rz_l = lx * sa + lz * ca
            front_l = clamp(0.5 - rz_l / (2 * RADIUS))
            flick = (1.0 + 0.10 * math.sin(t * sp1 + ph1)
                     + 0.04 * math.sin(t * sp2 + ph2))
            bright = clamp(base * flick)
            wide = clamp(bright * (0.40 + 0.60 * front_l))
            lev = int(wide * (GLOW_LEVELS - 1) + 0.5)
            light_state[idx] = (tone, lev, bright)
            shine = bright * (0.55 + 0.45 * front_l)
            for li, w in self.light_leaves[idx]:
                illum[li] += shine * w

        lights_on = 0
        # world-fixed key light expressed in the model's rotating frame
        lx_m = ca * KEY_LIGHT[0] + sa * KEY_LIGHT[2]
        lz_m = -sa * KEY_LIGHT[0] + ca * KEY_LIGHT[2]
        leaf_data = self.leaf_data
        leaf_colors = self.leaf_colors
        offsets = self.offsets
        glyph = self.glyph
        inv_2r = 1.0 / (2 * RADIUS)
        last_shade = SHADES - 1
        leaf_min = LEAF_BRIGHT_MIN
        leaf_step = LEAF_LEVEL_STEP
        leaf_last = LEAF_LEVELS - 1
        for idx, (x, y, z, kind, char, color, appear, size) in enumerate(self.model):
            if t < appear:
                continue
            rx = x * ca - z * sa
            rz = x * sa + z * ca          # bigger = farther away
            s = CAMERA / (CAMERA + rz)    # perspective
            sx = WIDTH / 2 + rx * s
            sy = BASE_Y + (y - TREE_H - rz * TILT) * s
            front = 0.5 - rz * inv_2r
            if front < 0.0:
                front = 0.0
            elif front > 1.0:
                front = 1.0
            if kind == "orn":           # pops in with a little overshoot
                shade = int(front * last_shade + 0.5)
                img = self.ornament(char, shade)
                k = progress(t, appear, appear + 0.6)
                grow = k + 0.5 * math.sin(k * math.pi)
                if k < 1:
                    img = pygame.transform.smoothscale(
                        img, (max(1, int(img.get_width() * grow)),
                              max(1, int(img.get_height() * grow))))
                items.append((rz - 22, img,
                              img.get_rect(center=(sx, sy)).topleft, 0))
                continue
            if kind == "light":
                lights_on += 1
                tone, lev, bright = light_state[idx]
                halo = self.glow_halo[tone][lev]
                core = self.glow_core[tone][lev]
                # soft outer halo behind the bulb, hot core in front of it
                items.append((rz + 0.02, halo,
                              halo.get_rect(center=(sx, sy)).topleft,
                              pygame.BLEND_RGB_ADD))
                lshade = min(last_shade, 2 + int(bright * (SHADES - 3) + 0.5))
                dx, dy = offsets[size]
                items.append((rz, glyph(char, color, lshade, size),
                              (sx - dx, sy - dy), 0))
                items.append((rz - 0.02, core,
                              core.get_rect(center=(sx, sy)).topleft,
                              pygame.BLEND_RGB_ADD))
                continue
            leaf = leaf_data[idx]
            if leaf is not None:
                # depth + directional key light + precomputed occlusion
                tone_off, occ_k, nx, ny_lit, nz = leaf
                dot = nx * lx_m + ny_lit + nz * lz_m
                facing = dot if dot > 0.0 else 0.0
                depth_b = 0.68 + 0.32 * front
                key_b = 0.82 + 0.26 * facing
                b = 0.36 + occ_k * depth_b * key_b
                lev = int((b - leaf_min) * leaf_step + 0.5)
                if lev < 0:
                    lev = 0
                elif lev > leaf_last:
                    lev = leaf_last
                li = illum[idx]
                if li > 0.05:
                    lit_lvl = 1 if li < 0.20 else (2 if li < 0.45 else 3)
                else:
                    lit_lvl = 0
                # perspective-based glyph size: foreground larger, background smaller
                if s > 1.10 and size < 2:
                    psize = size + 1
                elif s < 0.89 and size > 0:
                    psize = size - 1
                else:
                    psize = size
                dx, dy = offsets[psize]
                color = leaf_colors[tone_off + lev * 4 + lit_lvl]
                items.append((rz, glyph(char, color, last_shade, psize),
                              (sx - dx, sy - dy), 0))
                continue
            # trunk and snow leaves keep the original palette
            shade = int(front * last_shade + 0.5)
            dx, dy = offsets[size]
            items.append((rz, glyph(char, color, shade, size),
                          (sx - dx, sy - dy), 0))

        # gifts drop from the sky, bounce, and then turn with the tree
        for i, (image, a, r) in enumerate(self.gifts):
            start = 16.0 + i * 0.35
            if t < start:
                continue
            x, z = r * math.cos(a), r * math.sin(a)
            rx, rz = x * ca - z * sa, x * sa + z * ca
            s = CAMERA / (CAMERA + rz)
            gx, gy = WIDTH / 2 + rx * s, BASE_Y + 58 - rz * TILT * s
            surf = image.update(progress(t, start, start + 1.5))
            rect = surf.get_rect(midbottom=(gx, gy))
            items.append((rz, surf, rect.topleft, 0))

        items.sort(key=lambda item: item[0], reverse=True)   # far first
        screen.blits([(img, pos, None, flags)
                      for _, img, pos, flags in items], doreturn=False)

        if t >= 23.5:   # the sleigh crosses the sky every 12 seconds
            u = ((t - 23.5) % 12) / 8
            if u <= 1:
                x = -self.sleigh.get_width() + u * (WIDTH + self.sleigh.get_width())
                y = 75 + 18 * math.sin(u * math.pi * 3)
                screen.blit(self.sleigh, (x, y))

        if t >= 14:
            self.draw_star(screen, t)

        self.draw_snow(screen, t)

        if t >= 20:   # the text builds only after the tree is finished
            text, name = self.greeting
            for layer, y, start, end in ((text, 100, 20, 22.8),
                                         (name, 196, 22.8, 23.5)):
                surf = layer.update(progress(t, start, end))
                screen.blit(surf,
                            surf.get_rect(midtop=(WIDTH // 2, BASE_Y + y)))

        info = f"rotation {math.degrees(angle) % 360:05.1f}  lights {lights_on}"
        screen.blit(self.font.render(info, True, (120, 130, 165)), (12, 10))

    def draw_star(self, screen, t):
        """14s-16s: the star builds bottom-up like the tree. Then it shines."""
        cx, cy = WIDTH / 2, TOP_Y - 34
        glow = progress(t, 15.6, 16.2)
        if glow > 0:
            flash = 1 + 0.6 * math.sin(progress(t, 15.9, 16.9) * math.pi)
            halo = self.star_glow.copy()
            k = int(255 * min(1, glow * (0.85 + 0.15 * math.sin(t * 3))))
            halo.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
            size = int(190 * flash)
            halo = pygame.transform.smoothscale(halo, (size, size))
            screen.blit(halo, halo.get_rect(center=(cx, cy)),
                        special_flags=pygame.BLEND_RGB_ADD)
            for i in range(8):          # slowly turning, twinkling rays
                a = i * math.pi / 4 + t * 0.15
                length = 74 + (20 if i % 2 else 4) * math.sin(t * 3 + i)
                for d in range(44, int(length * glow), 7):
                    shade = max(1, SHADES - 1 - (d - 44) // 8)
                    screen.blit(self.glyph("*" if d % 2 else "+", GOLD, shade),
                                (cx + d * math.cos(a) - 3,
                                 cy + d * math.sin(a) - 6))
        star = self.star.update(progress(t, 14, 15.8))
        screen.blit(star, star.get_rect(center=(cx, cy)))

    def draw_snow(self, screen, t):
        for x, y, speed, phase, char in self.flakes:
            px = (x + 14 * math.sin(t + phase)) % WIDTH
            py = (y + speed * t) % HEIGHT
            screen.blit(self.glyph(char, SNOW, 4), (px, py))


def main():
    pygame.display.init()
    pygame.font.init()
    # shrink the window if the monitor is shorter than the picture
    screen_h = pygame.display.Info().current_h
    scale = min(1.0, screen_h * 0.85 / HEIGHT) if screen_h > 0 else 1.0
    window = pygame.display.set_mode((int(WIDTH * scale), int(HEIGHT * scale)))
    pygame.display.set_caption("ASCII Christmas Tree")
    canvas = pygame.Surface((WIDTH, HEIGHT))
    scene = Scene()
    clock = pygame.time.Clock()
    t, paused, running = 0.0, False, True

    while running:
        dt = min(clock.tick(FPS) / 1000, 0.1)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    t = 0.0
                elif event.key == pygame.K_s:
                    t = max(t, 25.0)
        if not paused:
            t += dt
        scene.draw(canvas, t)
        if scale < 1.0:
            pygame.transform.smoothscale(canvas, window.get_size(), window)
        else:
            window.blit(canvas, (0, 0))
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
