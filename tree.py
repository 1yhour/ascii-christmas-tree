"""3D animated ASCII Christmas tree.

Run:   python tree.py
Keys:  SPACE pause   R replay   S skip the build-up   ESC quit
Needs: pip install pygame-ce
Files needed in the same folder: art.py, ornaments.py, greeting.png
"""
import math
import random
from pathlib import Path

import pygame

import art
import ornaments

# ---------------- settings you can change ----------------
NAME = "Lyhour"
WIDTH, HEIGHT = 600, 900
FPS = 30
SPIN = 0.6              # radians per second
LEAVES = 4200
LIGHTS = 170
TIERS = 9               # layers of branches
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
BULBS = [(255, 204, 97), (255, 224, 140), (255, 179, 77)]


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def progress(t, start, end):
    """0 before start, 1 after end, smooth in between."""
    return clamp((t - start) / (end - start))


def bounce(k):
    """0 -> 1 like a dropped box that bounces twice."""
    if k < 0.6:
        return (k / 0.6) ** 2
    if k < 0.85:
        return 1 - 0.12 * (1 - ((k - 0.725) / 0.125) ** 2)
    return 1 - 0.04 * (1 - ((k - 0.925) / 0.075) ** 2)


# ---------------- the 3D model ----------------
def envelope(h):
    """Radius of the tree at h (0 = tip, 1 = base), with layered branches."""
    saw = (h * TIERS) % 1.0
    return RADIUS * h * (0.70 + 0.30 * saw)


def on_tree(h, angle, depth=1.0):
    r = envelope(h) * depth
    return r * math.cos(angle), TREE_H * h, r * math.sin(angle)


def build_model():
    """Return a list of points: (x, y, z, kind, char, color, appear_time).

    y is measured downward from the tip.
    """
    pts = []
    tau = 2 * math.pi

    # trunk
    for _ in range(420):
        y = random.uniform(TREE_H * 0.12, TREE_H + 45)
        a = random.uniform(0, tau)
        pts.append((24 * math.cos(a), y, 24 * math.sin(a), "leaf",
                    random.choice("#%|"), BROWN,
                    2.0 * (1 - y / (TREE_H + 45))))

    # leaves and the snow lying on them
    for _ in range(LEAVES):
        h = clamp(math.sqrt(random.random()), 0.02, 1.0)
        x, y, z = on_tree(h, random.uniform(0, tau), random.uniform(0.72, 1.0))
        grow = 0.4 + 3.4 * (1 - h) + random.uniform(0, 0.3)
        pts.append((x, y, z, "leaf", random.choice("##%%*"),
                    random.choice((GREEN, GREEN, DARK_GREEN, DARK_GREEN,
                                   FROST)), grow))
        if (h * TIERS) % 1.0 > 0.82 and random.random() < 0.13:
            pts.append((x, y - 4, z, "leaf", random.choice("*.+"), SNOW,
                        random.uniform(4.0, 6.0)))

    # ornaments, spread evenly with the golden angle
    def hang(names, count, low, high, start, offset, out=1.07):
        for i in range(count):
            h = low + (high - low) * (i + 0.5) / count
            x, y, z = on_tree(h, i * 2.39996 + offset, out)
            pts.append((x, y, z, "orn", names[i % len(names)], None,
                        start + 2.0 * i / count))

    hang(("ribbon", "ribbon2"), 24, 0.14, 0.96, 6.0, 0.0, 1.02)
    hang(("white", "blue", "porcelain"), 18, 0.20, 0.94, 8.0, 1.1)
    hang(("red",), 16, 0.16, 0.95, 8.8, 2.3)
    hang(("flake",), 14, 0.18, 0.92, 9.6, 3.4)
    hang(("star",), 11, 0.20, 0.90, 10.4, 4.5)
    hang(("berry",), 20, 0.08, 0.97, 11.0, 5.3)
    hang(("bird", "bird2"), 10, 0.15, 0.88, 11.8, 0.6, 1.12)

    # lights
    for i in range(LIGHTS):
        h = math.sqrt(random.uniform(0.02, 0.98))
        x, y, z = on_tree(h, random.uniform(0, tau), 1.03)
        pts.append((x, y, z, "light", random.choice("@o*"),
                    random.choice(BULBS), 9.0 + 5.0 * i / LIGHTS))
    return pts


# ---------------- drawing helpers ----------------
def make_glow(radius, color):
    """A soft round light, to be added on top of the picture."""
    surf = pygame.Surface((radius * 2, radius * 2))
    for r in range(radius, 0, -1):
        k = (1 - r / radius) ** 1.6 * 0.55
        pygame.draw.circle(surf, [int(c * k) for c in color],
                           (radius, radius), r)
    return surf


class Scene:
    def __init__(self):
        self.font = pygame.font.SysFont(
            "consolas,menlo,dejavusansmono,couriernew", 11, bold=True)
        self.big = pygame.font.SysFont(
            "consolas,menlo,dejavusansmono,couriernew", 16, bold=True)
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
        self.glows = {c: make_glow(13, c) for c in BULBS}
        self.star_glow = make_glow(95, GOLD)
        small = pygame.font.SysFont(
            "consolas,menlo,dejavusansmono,couriernew", 7, bold=True)
        self.sprites = ornaments.make_all(small)
        self.shaded = {}
        self.sleigh = art.make_sleigh(self.font)
        self.gifts = ornaments.make_gifts(small)

        # the star: each cell gets its own start point for the fly-in
        self.star_cells = [
            (x, y, tile, random.uniform(0, 6.3), random.uniform(120, 380),
             random.uniform(0, 0.6))
            for x, y, tile in ornaments.topper(small)]
        self.greeting = self.make_greeting()

    def glyph(self, char, color, shade=SHADES - 1):
        """Render each (char, color, shade) once, then reuse it."""
        key = (char, color, shade)
        if key not in self.cache:
            k = 0.30 + 0.70 * shade / (SHADES - 1)
            self.cache[key] = self.font.render(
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
        return ground

    def make_greeting(self):
        """Turn greeting.png into a picture made of characters."""
        path = Path(__file__).with_name("greeting.png")
        mask = pygame.image.load(str(path))
        w, h = mask.get_size()
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(0, h, 4):
            for x in range(0, w, 4):
                if mask.get_at((x, y))[0] > 100:
                    img = self.glyph(random.choice("#%@*"), SNOW)
                    out.blit(img, img.get_rect(center=(x, y)))
        name = self.big.render(f"~ from {NAME} ~", True, GOLD)
        full = pygame.Surface((w, h + 34), pygame.SRCALPHA)
        full.blit(out, (0, 0))
        full.blit(name, name.get_rect(center=(w // 2, h + 20)))
        return full

    def ornament(self, name, shade):
        key = (name, shade)
        if key not in self.shaded:
            img = pygame.transform.smoothscale_by(self.sprites[name], 1.3)
            k = int(255 * (0.55 + 0.45 * shade / (SHADES - 1)))
            img.fill((k, k, k, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.shaded[key] = img
        return self.shaded[key]

    def add_glow(self, items, depth, color, x, y):
        """Queue a glow just in front of its bulb, so gifts can hide it."""
        glow = self.glows[color]
        items.append((depth - 0.01, glow, glow.get_rect(center=(x, y)).topleft,
                      pygame.BLEND_RGB_ADD))

    def draw(self, screen, t):
        screen.blit(self.sky, (0, 0))
        for x, y, char, phase in self.stars:
            shade = int(2.5 + 2.4 * math.sin(t * 2 + phase))
            screen.blit(self.glyph(char, SNOW, shade), (x, y))
        screen.blit(self.ground, (0, 0))

        # rotate + project every visible point
        angle = t * SPIN
        ca, sa = math.cos(angle), math.sin(angle)
        items = []          # (depth, image, position)
        lights_on = 0
        for x, y, z, kind, char, color, appear in self.model:
            if t < appear:
                continue
            rx = x * ca - z * sa
            rz = x * sa + z * ca          # bigger = farther away
            s = CAMERA / (CAMERA + rz)    # perspective
            sx = WIDTH / 2 + rx * s
            sy = BASE_Y + (y - TREE_H - rz * TILT) * s
            front = clamp(0.5 - rz / (2 * RADIUS))
            shade = int(front * (SHADES - 1) + 0.5)
            if kind == "orn":           # pops in with a little overshoot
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
                twinkle = math.sin(t * 4 + x * 0.3 + y * 0.7)
                if twinkle > -0.4:
                    shade = SHADES - 1
                    if front > 0.35:
                        self.add_glow(items, rz, color, sx, sy)
                else:
                    shade = 1
            items.append((rz, self.glyph(char, color, shade),
                          (sx - 3, sy - 6), 0))

        # gifts drop from the sky, bounce, and then turn with the tree
        for i, (image, a, r) in enumerate(self.gifts):
            start = 15.5 + i * 0.3
            if t < start:
                continue
            x, z = r * math.cos(a), r * math.sin(a)
            rx, rz = x * ca - z * sa, x * sa + z * ca
            s = CAMERA / (CAMERA + rz)
            gx, gy = WIDTH / 2 + rx * s, BASE_Y + 58 - rz * TILT * s
            k = progress(t, start, start + 1.3)
            drop = (1 - bounce(k)) * 420
            w = image.get_width()
            shadow = pygame.Surface((w + 16, 14), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, int(120 * k)),
                                shadow.get_rect())
            items.append((rz + 0.1, shadow,
                          shadow.get_rect(center=(gx, gy)).topleft, 0))
            rect = image.get_rect(midbottom=(gx, gy - drop))
            items.append((rz, image, rect.topleft, 0))

        items.sort(key=lambda item: item[0], reverse=True)   # far first
        screen.blits([(img, pos, None, flags)
                      for _, img, pos, flags in items], doreturn=False)

        if t >= 19:   # the sleigh crosses the sky every 12 seconds
            u = ((t - 19) % 12) / 8
            if u <= 1:
                x = -self.sleigh.get_width() + u * (WIDTH + self.sleigh.get_width())
                y = 75 + 18 * math.sin(u * math.pi * 3)
                screen.blit(self.sleigh, (x, y))

        if t >= 14:
            self.draw_star(screen, t)

        self.draw_snow(screen, t)

        if t >= 20:
            self.greeting.set_alpha(int(255 * progress(t, 20, 22)))
            screen.blit(self.greeting,
                        self.greeting.get_rect(midtop=(WIDTH // 2, BASE_Y + 110)))

        info = f"rotation {math.degrees(angle) % 360:05.1f}  lights {lights_on}"
        screen.blit(self.font.render(info, True, (120, 130, 165)), (12, 10))

    def draw_star(self, screen, t):
        """14s-16s: sparks fly in and build the star. Then it shines."""
        cx, cy, half = WIDTH / 2, TOP_Y - 34, 58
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
        parts = []
        for x, y, tile, angle, dist, delay in self.star_cells:
            k = progress(t, 14 + delay, 15.4 + delay)
            away = (1 - k) * dist
            turn = angle + k * 4
            parts.append((tile, (cx - half + x + away * math.cos(turn),
                                 cy - half + y + away * math.sin(turn))))
        screen.blits(parts, doreturn=False)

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
                    t = max(t, 23.0)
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
