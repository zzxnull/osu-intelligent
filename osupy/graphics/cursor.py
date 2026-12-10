import pygame
from collections import deque
from config.settings import CYAN, BLUE, WHITE, SCALE

_trail = deque(maxlen=15)


def draw_cursor(screen, position=None):

    if position is None:
        pos = pygame.mouse.get_pos()
    else:
        pos = (
            int(position[0] * SCALE),
            int(position[1] * SCALE)
        )

    _trail.append(pos)

    # Draw cursor trail
    for i, (tx, ty) in enumerate(_trail):

        fraction = (i + 1) / len(_trail)
        radius = int(3 + 5 * fraction)

        pygame.draw.circle(
            screen,
            BLUE,
            (tx, ty),
            radius
        )

    # Outer ring
    pygame.draw.circle(screen, WHITE, pos, 16, 2)

    # Cyan core
    pygame.draw.circle(screen, CYAN, pos, 10)

    # Center
    pygame.draw.circle(screen, WHITE, pos, 4)