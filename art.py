"""Original "ASCII art" sprites built from small monospace characters.

Shapes are described as polygons, circles and lines in pixel coordinates,
then stamped onto a transparent Surface one character at a time.
"""
import math
import random

import pygame

GOLD = (255, 204, 60)
LIGHT_GOLD = (255, 240, 160)
AMBER = (232, 150, 35)
RED = (220, 45, 55)
DARK_RED = (165, 28, 44)
WHITE = (242, 244, 250)
SKIN = (240, 188, 150)
BLACK = (110, 112, 135)
BROWN = (176, 112, 62)
DARK_BROWN = (128, 80, 50)
TAN = (222, 180, 126)
SACK = (170, 132, 80)
GREEN = (60, 190, 105)
BLUE = (80, 150, 240)


class _Canvas:
    """A transparent surface that only ever receives characters."""

    def __init__(self, font, width, height):
        self.font = font
        self.surface = pygame.Surface((width, height), pygame.SRCALPHA)
        self.rng = random.Random(width * 1000 + height)  # repeatable texture
        self._cache = {}

    def put(self, x, y, char, color):
        """Stamp one character centred on (x, y)."""
        key = (char, color)
        image = self._cache.get(key)
        if image is None:
            image = self.font.render(char, True, color)
            box = image.get_bounding_rect()
            if box.width and box.height:
                image = image.subsurface(box).copy()
            self._cache[key] = image
        self.surface.blit(image, image.get_rect(center=(round(x), round(y))))

    def _fill_mask(self, mask_surface, color, chars, step):
        width, height = self.surface.get_size()
        y = step // 2
        while y < height:
            x = step // 2
            while x < width:
                if mask_surface.get_at((x, y))[3]:
                    shade = self.rng.uniform(0.9, 1.08)
                    tone = tuple(min(255, int(c * shade // 4 * 4)) for c in color)
                    self.put(x, y, self.rng.choice(chars), tone)
                x += step
            y += step

    def polygon(self, points, color, chars="#%@", step=4):
        mask = pygame.Surface(self.surface.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), points)
        self._fill_mask(mask, color, chars, step)

    def ellipse(self, rect, color, chars="#%@", step=4):
        mask = pygame.Surface(self.surface.get_size(), pygame.SRCALPHA)
        pygame.draw.ellipse(mask, (255, 255, 255, 255), rect)
        self._fill_mask(mask, color, chars, step)

    def line(self, points, color, chars="=", step=3):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            count = max(1, int(math.hypot(x2 - x1, y2 - y1) / step))
            for i in range(count + 1):
                t = i / count
                self.put(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         self.rng.choice(chars), color)


def _star_points(cx, cy, outer, inner):
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else inner
        angle = -math.pi / 2 + i * math.pi / 5
        points.append((cx + radius * math.cos(angle),
                       cy + radius * math.sin(angle)))
    return points


def make_star(font):
    """Golden five-pointed tree-topper star with short rays (120x120)."""
    art = _Canvas(font, 120, 120)
    cx = cy = 60
    # Short rays sit in the gaps between the points of the star
    for i in range(5):
        angle = -math.pi / 2 + math.pi / 5 + i * 2 * math.pi / 5
        dx, dy = math.cos(angle), math.sin(angle)
        for radius, char, color in ((30, "*", LIGHT_GOLD), (37, "+", GOLD),
                                    (44, ":", GOLD), (50, ".", AMBER)):
            art.put(cx + dx * radius, cy + dy * radius, char, color)
    art.polygon(_star_points(cx, cy, 48, 21), AMBER, "*o=", step=4)
    art.polygon(_star_points(cx, cy, 40, 18), GOLD, "#%@", step=4)
    art.polygon(_star_points(cx, cy, 21, 10), LIGHT_GOLD, "@#", step=4)
    art.line([(cx - 3, cy), (cx + 3, cy)], WHITE, "@", step=3)
    return art.surface


def _reindeer(art, x, red_nose):
    """Draw a reindeer facing right; x is its rump."""
    # far legs first, so the body overlaps them
    art.line([(x + 9, 58), (x + 3, 68), (x + 6, 78)], DARK_BROWN, "|/", 3)
    art.line([(x + 32, 58), (x + 41, 65), (x + 37, 74)], DARK_BROWN, "|\\", 3)
    art.ellipse((x, 45, 39, 18), BROWN, "%&#", step=3)
    # near legs
    art.line([(x + 6, 59), (x - 3, 69), (x - 3, 80)], BROWN, "%#", 3)
    art.line([(x + 34, 59), (x + 45, 69), (x + 50, 78)], BROWN, "%#", 3)
    for hoof in ((x - 3, 82), (x + 6, 79), (x + 37, 75), (x + 51, 80)):
        art.put(hoof[0], hoof[1], "=", TAN)
    # tail, neck, head, ear
    art.line([(x, 48), (x - 3, 44)], WHITE, "*", 3)
    art.polygon([(x + 27, 49), (x + 38, 33), (x + 46, 37), (x + 39, 54)],
                BROWN, "%#", step=3)
    art.ellipse((x + 37, 28, 20, 13), BROWN, "%&#", step=3)
    art.line([(x + 39, 29), (x + 34, 25)], TAN, "<", 3)
    # antlers
    art.line([(x + 43, 27), (x + 40, 18), (x + 43, 9)], TAN, "Y|", 3)
    art.line([(x + 40, 18), (x + 33, 13)], TAN, "\\", 3)
    art.line([(x + 44, 27), (x + 50, 19), (x + 57, 16)], TAN, "Y/", 3)
    art.line([(x + 50, 19), (x + 49, 11)], TAN, "|", 3)
    # eye, nose, collar with a bell
    art.put(x + 49, 32, "o", WHITE)
    art.put(x + 57, 36, "@", (255, 60, 60) if red_nose else BLACK)
    art.line([(x + 34, 40), (x + 42, 48)], RED, "=", 3)
    art.put(x + 40, 50, "o", GOLD)


def make_sleigh(font):
    """Santa in a red sleigh pulled by two reindeer, facing right (230x90)."""
    art = _Canvas(font, 230, 90)

    # sack of gifts at the back of the sleigh
    art.ellipse((5, 20, 35, 37), SACK, "&%8", step=3)
    art.polygon([(16, 23), (13, 13), (22, 17), (29, 12), (27, 23)],
                SACK, "%&", step=3)
    art.line([(15, 23), (29, 23)], GOLD, "=", 3)
    art.polygon([(3, 27), (14, 24), (17, 35), (6, 38)], GREEN, "#", step=3)
    art.line([(8, 26), (12, 36)], WHITE, "|", 3)

    # Santa: coat, belt, arm, face, beard, hat
    art.ellipse((39, 30, 27, 31), RED, "#%@", step=3)
    art.line([(41, 49), (64, 49)], BLACK, "=", 3)
    art.put(55, 49, "o", GOLD)
    art.ellipse((46, 18, 16, 15), SKIN, "o0", step=3)
    art.ellipse((48, 28, 18, 15), WHITE, "&@%", step=3)
    art.polygon([(45, 21), (62, 20), (53, 7), (38, 12)], RED, "#%", step=3)
    art.line([(45, 21), (63, 20)], WHITE, "@", 3)
    art.put(37, 13, "@", WHITE)
    art.put(57, 24, "*", BLACK)
    art.put(62, 28, "o", (245, 120, 110))
    art.line([(57, 41), (68, 45), (76, 40)], RED, "#%", 3)
    art.put(79, 39, "@", WHITE)

    # sleigh body with a high curled front, gold trim and runner
    body = [(2, 40), (8, 39), (17, 51), (31, 55), (60, 54), (75, 48),
            (82, 36), (91, 34), (93, 41), (87, 43), (85, 57), (76, 70),
            (17, 70), (7, 60)]
    art.polygon(body, DARK_RED, "#%=", step=3)
    art.line([(2, 39), (8, 39), (17, 50), (31, 54), (60, 53), (75, 47),
              (82, 35), (91, 33), (94, 40), (89, 43)], GOLD, "=~", 3)
    art.line([(23, 62), (70, 62)], GOLD, "~*", 5)
    for x in (24, 65):
        art.line([(x, 72), (x, 80)], AMBER, "|", 3)
    art.line([(4, 77), (10, 83), (20, 84), (80, 84), (91, 80), (97, 72),
              (94, 66), (88, 68)], GOLD, "=", 3)

    # reins run from Santa's hand to both collars
    art.line([(80, 40), (105, 52), (137, 44)], AMBER, "-~", 4)
    art.line([(143, 45), (174, 55), (201, 44)], AMBER, "-~", 4)

    _reindeer(art, 103, red_nose=False)
    _reindeer(art, 167, red_nose=True)
    return art.surface


def make_gift(font, width, height, body_rgb, ribbon_rgb):
    """Wrapped present, about width x height px, with ribbon and bow."""
    width, height = max(16, int(width)), max(18, int(height))
    body_rgb, ribbon_rgb = tuple(body_rgb), tuple(ribbon_rgb)
    art = _Canvas(font, width, height)

    bow = max(6, int(height * 0.24))        # room for the bow on top
    lid = max(6, int(height * 0.18))
    cx = width / 2
    band = max(5, width // 6)
    lighter = tuple(min(255, int(c * 1.25) + 15) for c in body_rgb)
    darker = tuple(int(c * 0.7) for c in body_rgb)

    def box(x, y, w, h, color, chars):
        art.polygon([(x, y), (x + w - 1, y), (x + w - 1, y + h - 1),
                     (x, y + h - 1)], color, chars, step=3)

    top = bow + lid
    box(2, top, width - 4, height - top, body_rgb, "#%=")
    box(width - 2 - max(3, width // 8), top, max(3, width // 8),
        height - top, darker, "%:")
    box(0, bow, width, lid, lighter, "=#")
    box(cx - band / 2, bow, band, height - bow, ribbon_rgb, "|#")

    # bow: two loops, two tails and a knot
    reach = max(7, width * 0.27)
    for side in (-1, 1):
        art.line([(cx, bow - 1), (cx + side * reach * 0.55, 2),
                  (cx + side * reach, 3), (cx + side * reach * 0.85, bow - 2),
                  (cx, bow - 1)], ribbon_rgb, "@&o", 3)
        art.line([(cx, bow), (cx + side * reach * 0.6, bow + lid)],
                 ribbon_rgb, "*~", 3)
    art.put(cx, bow - 1, "@", WHITE)
    return art.surface
