"""Shaded ASCII sprites: ornaments, the topper star and the gift boxes."""
import math
import random

import pygame

CW, CH = 3, 4                      # size of one character cell, in pixels
WHITE, BLUE, RED = (238, 240, 248), (42, 70, 175), (205, 40, 45)
GOLD, NAVY, GREEN = (255, 200, 70), (30, 40, 100), (35, 130, 80)


def mix(color, k):
    """k < 1 darkens, k > 1 moves toward white."""
    if k <= 1:
        return tuple(int(c * k) for c in color)
    return tuple(int(c + (255 - c) * min(1, k - 1)) for c in color)


def inside(x, y, poly):
    """Is the point inside the polygon?"""
    hit = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def cells(font, w, h, color_at):
    """Ask color_at(x, y) for every cell. Return [(x, y, small_surface)]."""
    glyphs, out = {}, []
    for y in range(0, int(h), CH):
        for x in range(0, int(w), CW):
            color = color_at(x + CW / 2, y + CH / 2)
            if color is None:
                continue
            if color not in glyphs:
                tile = pygame.Surface((CW, CH), pygame.SRCALPHA)
                tile.fill((*mix(color, 0.8), 255))      # solid body
                ch = font.render(random.choice("%#@&"), True, mix(color, 1.25))
                tile.blit(ch, ch.get_rect(center=(CW / 2, CH / 2)))
                glyphs[color] = tile
            out.append((x, y, glyphs[color]))
    return out


def paint(font, w, h, color_at):
    surf = pygame.Surface((int(w), int(h)), pygame.SRCALPHA)
    surf.blits([(t, (x, y)) for x, y, t in cells(font, w, h, color_at)])
    return surf


class Reveal:
    """A picture that builds itself from the bottom up, like the tree."""

    def __init__(self, size, parts):
        """parts is a list of (x, y, small_surface)."""
        height = size[1]
        self.parts = sorted(
            parts, key=lambda p: 1 - p[1] / height + random.uniform(0, 0.18))
        self.surface = pygame.Surface(size, pygame.SRCALPHA)
        self.shown = 0

    def update(self, k):
        """k goes from 0 (empty) to 1 (complete)."""
        target = int(len(self.parts) * max(0.0, min(1.0, k)))
        if target < self.shown:                 # replay: start again
            self.surface.fill((0, 0, 0, 0))
            self.shown = 0
        for x, y, tile in self.parts[self.shown:target]:
            self.surface.blit(tile, (x, y))
        self.shown = target
        return self.surface


def steps(k):
    return round(k * 8) / 8          # few shades = fewer glyphs to render


def ball(font, radius, color, pattern=None):
    """A glossy sphere lit from the top left."""
    def color_at(x, y):
        nx, ny = (x - radius) / radius, (y - radius - 4) / radius
        d = nx * nx + ny * ny
        if y < 5 and abs(x - radius) < 4:
            return GOLD                               # cap
        if d > 1:
            return None
        nz = math.sqrt(1 - d)
        light = max(0, -0.5 * nx - 0.6 * ny + 0.62 * nz)
        base = color
        if pattern and math.sin(nx * 9) * math.sin(ny * 9 + nx * 3) > 0.25:
            base = pattern
        if (nx + 0.4) ** 2 + (ny + 0.4) ** 2 < 0.05:
            return WHITE                              # shine
        return mix(base, steps(0.4 + 0.85 * light))
    return paint(font, radius * 2, radius * 2 + 4, color_at)


def star_points(cx, cy, outer, inner, n):
    pts = []
    for i in range(n * 2):
        a = -math.pi / 2 + i * math.pi / n
        r = outer if i % 2 == 0 else inner
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def striped_star(font, r=15):
    poly = star_points(r, r, r, r * 0.38, 6)

    def color_at(x, y):
        if not inside(x, y, poly):
            return None
        return WHITE if int((x + y) // 4) % 2 else (60, 95, 200)
    return paint(font, r * 2, r * 2, color_at)


def snowflake(font, r=14):
    surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    for i in range(6):
        a = i * math.pi / 3
        for d in range(3, r - 1, 3):
            img = font.render("*", True, WHITE)
            pos = (r + d * math.cos(a), r + d * math.sin(a))
            surf.blit(img, img.get_rect(center=pos))
            if d in (6, 9):
                for side in (-0.9, 0.9):
                    tip = (pos[0] + 4 * math.cos(a + side),
                           pos[1] + 4 * math.sin(a + side))
                    surf.blit(img, img.get_rect(center=tip))
    return surf


def cardinal(font, flip=False):
    body = [(2, 17), (9, 12), (12, 6), (17, 0), (19, 6), (24, 9), (21, 11),
            (19, 17), (12, 19), (8, 17)]

    def color_at(x, y):
        if not inside(x, y, body):
            return None
        if x > 21:
            return (245, 150, 40)                       # beak
        if 18 < x < 21 and 6 < y < 11:
            return (40, 10, 10)                         # face mask
        return mix(RED, steps(1.15 - y / 45))
    surf = paint(font, 27, 21, color_at)
    return pygame.transform.flip(surf, flip, False)


def berries(font):
    surf = pygame.Surface((30, 26), pygame.SRCALPHA)
    for x, y in ((8, 7), (19, 4), (24, 14), (13, 16), (4, 18), (19, 21)):
        small = ball(font, 4, (50, 80, 200))
        surf.blit(small, (x - 4, y - 5), (0, 4, 8, 8))
    return surf


def ribbon(font, flip=False):
    """A wavy striped ribbon piece."""
    stripes = (RED, RED, GOLD, BLUE, RED, GREEN)

    def color_at(x, y):
        centre = 9 + y * 0.42 + 5 * math.sin(y / 8)
        across = x - centre
        if not 0 <= across < 15:
            return None
        fold = 0.85 + 0.3 * math.sin(y / 6)
        return mix(stripes[int(across // 2.5)], steps(fold))
    surf = paint(font, 44, 44, color_at)
    return pygame.transform.flip(surf, flip, False)


def make_all(font):
    return {
        "white": ball(font, 14, WHITE), "blue": ball(font, 13, BLUE),
        "porcelain": ball(font, 12, WHITE, BLUE),
        "red": ball(font, 9, RED), "star": striped_star(font),
        "flake": snowflake(font), "bird": cardinal(font),
        "bird2": cardinal(font, True), "berry": berries(font),
        "ribbon": ribbon(font), "ribbon2": ribbon(font, True),
    }


def topper(font, size=116):
    """A faceted gold star. Returns its cells so they can fly in one by one."""
    c = size / 2
    poly = star_points(c, c, c, c * 0.42, 5)

    def color_at(x, y):
        if not inside(x, y, poly):
            return None
        a = (math.atan2(y - c, x - c) + math.pi / 2) % (2 * math.pi)
        facet = int(a / (math.pi / 5)) % 2          # light / dark halves
        d = math.hypot(x - c, y - c) / c
        if d < 0.13:
            return (255, 250, 215)
        base = (255, 215, 85) if facet else (205, 135, 30)
        return mix(base, steps(1.35 - 0.55 * d))
    return cells(font, size, size, color_at)


def gift(font, w, h, paper, rib, plaid=False):
    """A box with front, side and top faces, ribbon and bow."""
    d, bow = int(w * 0.28), 18
    top_y = bow
    front_y = bow + d
    top = [(0, front_y), (d, top_y), (w + d, top_y), (w, front_y)]
    side = [(w, front_y), (w + d, top_y), (w + d, top_y + h), (w, front_y + h)]

    def paper_at(u, v):
        if plaid and (u % 16 < 4 or v % 16 < 4):
            return mix(paper, 0.55) if (u % 16 < 4) != (v % 16 < 4) else NAVY
        if plaid and (u % 16 == 9 or v % 16 == 9):
            return WHITE
        return paper

    def color_at(x, y):
        # bow: two loops and a knot on the lid
        cx, cy = (w + d) / 2, top_y + d / 2 - 4
        for side_x in (-1, 1):
            dx, dy = x - (cx + side_x * w * 0.17), y - (cy - 5)
            e = (dx / (w * 0.18)) ** 2 + (dy / 9) ** 2
            if 0.25 < e <= 1:
                return mix(rib, steps(1.25 - e * 0.45))
        if (x - cx) ** 2 + (y - cy) ** 2 < 36:
            return mix(rib, 0.75)
        if x < w and front_y <= y < front_y + h:
            u, v = x, y - front_y
            base = rib if abs(u - w / 2) < w * 0.09 else paper_at(u, v)
            k = 1.1 - 0.35 * v / h
        elif inside(x, y, top):
            u = x - (front_y - y)                    # undo the slant
            base = rib if abs(u - w / 2) < w * 0.09 else paper_at(u, y)
            k = 1.28
        elif inside(x, y, side):
            u, v = x - w, y - front_y + (x - w)
            base = rib if abs(u - d / 2) < d * 0.16 else paper_at(u, v)
            k = 0.6
        else:
            return None
        return mix(base, steps(k))
    size = (w + d, front_y + h)
    return Reveal(size, cells(font, *size, color_at))


def make_gifts(font):
    """[(reveal, angle around the tree, distance from the trunk)]"""
    specs = (
        (62, 46, (190, 45, 50), BLUE, True, 0.2, 178),
        (44, 54, (45, 60, 140), RED, False, 1.0, 215),
        (74, 30, WHITE, RED, True, 1.9, 190),
        (40, 34, (240, 240, 245), GREEN, False, 2.7, 225),
        (58, 50, (170, 35, 40), WHITE, False, 3.5, 185),
        (48, 36, (60, 90, 190), GOLD, False, 4.3, 222),
        (66, 40, (200, 60, 55), NAVY, True, 5.1, 188),
        (36, 32, (225, 225, 235), BLUE, False, 5.8, 228))
    return [(gift(font, w, h, p, r, plaid), a, dist)
            for w, h, p, r, plaid, a, dist in specs]
