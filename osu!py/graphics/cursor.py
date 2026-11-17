import pygame
from collections import deque
from config.settings import CYAN, BLUE, WHITE

# Keep a rolling history of recent mouse positions for the trail
_trail = deque(maxlen=15)

def draw_cursor(screen):
    pos = pygame.mouse.get_pos()
    _trail.append(pos)

    # 1. Draw smooth cursor trail
    for i, (tx, ty) in enumerate(_trail):
        # Older points in the deque get smaller and fade in color intensity
        fraction = (i + 1) / len(_trail)
        radius = int(3 + 5 * fraction)
        
        # Interpolated blue-to-cyan trail color
        trail_color = BLUE
        pygame.draw.circle(screen, trail_color, (tx, ty), radius)

    # 2. Draw glowing cursor core
    # Outer soft glow ring
    pygame.draw.circle(screen, WHITE, pos, 16, 2)
    # Inner bright cyan core
    pygame.draw.circle(screen, CYAN, pos, 10)
    # Center white dot for crisp tracking
    pygame.draw.circle(screen, WHITE, pos, 4)