"""Step 1: draw ASCII characters in a Pygame window."""
import random

import pygame

WIDTH, HEIGHT = 600, 800
FPS = 30
BACKGROUND = (10, 14, 32)    # dark blue (red, green, blue)
GREEN = (80, 200, 100)
WHITE = (220, 220, 235)
CHARS = "#%*"
ROWS = 25                    # rows in the tree
GAP_X, GAP_Y = 10, 18        # space between characters, in pixels
TOP = 150                    # y position of the tree tip


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("ASCII Christmas Tree - Step 1")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas,menlo,couriernew", 16, bold=True)

    # Render each character once, then reuse the image (much faster)
    leaves = [font.render(c, True, GREEN) for c in CHARS]
    dot = font.render(".", True, WHITE)

    # Choose positions once, so nothing jumps around between frames
    stars = [(random.randrange(WIDTH), random.randrange(HEIGHT))
             for _ in range(150)]
    tree = []
    for row in range(ROWS):
        count = 2 * row + 1
        start_x = WIDTH // 2 - row * GAP_X
        for i in range(count):
            position = (start_x + i * GAP_X, TOP + row * GAP_Y)
            tree.append((random.choice(leaves), position))

    running = True
    while running:
        # 1. Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # 2. Draw
        screen.fill(BACKGROUND)
        for position in stars:
            screen.blit(dot, position)
        for image, position in tree:
            screen.blit(image, position)

        # 3. Show the frame and wait
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()