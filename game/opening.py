"""PLAY에서만 재생되는 배수로 붕괴 장면."""

from math import cos, pi, sin


SURFACE_DURATION = 2.25
WALL_IMPACT_TIME = 0.58

SURFACE_ART = "environments/story/opening_surface.png"
GAP_ART = "environments/story/opening_gap.png"
WALL_ART = "environments/story/opening_wall.png"
DUST_ART = "environments/story/opening_dust.png"
BRIDGE_TOP = 61
BRIDGE_BREAK = 0.91


def draw_surface(backend, assets, elapsed, width, height):
    backend.begin((12, 17, 24))
    backend.image(assets / SURFACE_ART, (0, 0, 266, 200), (0, 0, width, height))

    def sprite(path, source, x, y, w, h, *, flip=False, angle=0.0):
        left, right = round(width * x / 266), round(width * (x + w) / 266)
        backend.image(assets / path, source, (left, height - round(3 * (y + h)), right - left, 3 * h),
                      flip, angle)

    if elapsed >= BRIDGE_BREAK:
        sprite(GAP_ART, (0, 0, 74, 52), 106, BRIDGE_TOP, 74, 52)
        for x, depth, delay, turn in ((113, 20, 0.0, 1.0), (143, 22, 0.055, -0.72)):
            falling = max(0, elapsed - BRIDGE_BREAK - delay)
            sprite(SURFACE_ART, (x, BRIDGE_TOP, 30, depth),
                   x, BRIDGE_TOP + 123 * falling ** 2, 30, depth, angle=falling * turn)

    walk = (1 - cos(pi * min(1, elapsed / 0.86))) / 2
    fall = max(0, elapsed - 1.02)
    drop = 130 * fall ** 2
    x = 97 + 34 * walk - 7 * fall
    sibling_x = 169 - 18 * walk + 5 * fall
    hop = 4 * sin(pi * max(0, min(1, (elapsed - 0.26) / 0.42)))
    frame = 0
    if fall:
        frame = 6
    elif hop > 0.1:
        frame = 5 if elapsed < 0.47 else 6
    elif elapsed < 0.86:
        frame = 1 + int(elapsed * 11) % 4
    bounce = abs(sin(elapsed * 19)) if elapsed < 0.86 else 0
    sprite("characters/player/raincoat_child.png", (frame * 21, 0, 21, 22),
           x - 10, BRIDGE_TOP + drop - hop - 20, 21, 22)
    sprite("characters/story/sibling.png", (0, 0, 8, 15),
           sibling_x - 4, BRIDGE_TOP + drop - 15 - bounce, 8, 15, flip=True, angle=-0.27 * fall)

    if 0.86 <= elapsed < 1.52:
        age = elapsed - 0.86
        frame = min(2, int(age * 5))
        sprite(DUST_ART, (frame * 24, 0, 24, 12), 130, BRIDGE_TOP - 9 + age * 13, 24, 12)
        for drift, size in ((-14, 4), (18, 3), (5, 5)):
            sprite(WALL_ART, (0, 0, 18, 18), 142 + drift * age,
                   BRIDGE_TOP + 86 * age ** 2 - 5, size, size, angle=age * drift / 3)

    dark = max(0, 1 - elapsed / 0.28, (elapsed - 1.88) / (SURFACE_DURATION - 1.88))
    if dark:
        backend.overlay((0, 0, width, height), (0, 0, 0, round(255 * min(1, dark))))


def draw_wall_impact(sprite, x, floor_y, elapsed):
    if elapsed is None or elapsed >= 0.84:
        sprite(WALL_ART, (0, 0, 18, 18), x - 5, floor_y - 5, 10, 5)
    else:
        fall = min(1, elapsed / WALL_IMPACT_TIME)
        lift = 65 * (1 - fall ** 2)
        sprite(WALL_ART, (0, 0, 18, 18), x - 9, floor_y - 18 - lift, 18, 18,
               angle=0.18 * (1 - fall))
    if elapsed is not None and WALL_IMPACT_TIME <= elapsed < 1.18:
        age = elapsed - WALL_IMPACT_TIME
        frame = min(2, int(age * 5))
        sprite(DUST_ART, (frame * 24, 0, 24, 12), x - 12, floor_y - 12 - age * 7, 24, 12)
