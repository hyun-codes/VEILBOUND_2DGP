"""PLAY에서만 재생되는 배수로 붕괴 장면."""

from math import cos, pi, sin


SURFACE_DURATION = 1.72
SHAFT_DURATION = 1.18
OPENING_LEAD_IN = SURFACE_DURATION + SHAFT_DURATION
WALL_IMPACT_TIME = 0.58

SURFACE_ART = "environments/story/opening_surface.png"
GAP_ART = "environments/story/opening_gap.png"
SHAFT_ART = "environments/story/opening_shaft.png"
WALL_ART = "environments/story/opening_wall.png"
DUST_ART = "environments/story/opening_dust.png"
BRIDGE_TOP = 61
BRIDGE_BREAK = 0.91
CHILDREN_FALL = 1.02


def draw_escape_surface(backend, assets, elapsed, width, height):
    backend.image(assets / SURFACE_ART, (0, 0, 266, 200), (0, 0, width, height))
    backend.image(assets / GAP_ART, (0, 0, 74, 52), (318, height - 339, 222, 156))
    walking = max(0, min(1, (elapsed - 0.20) / 1.45))
    frame = 1 + int(elapsed * 11) % 4 if 0 < walking < 1 else 0
    backend.image(assets / "characters/player/raincoat_child.png", (frame * 21, 0, 21, 22),
                  (round(565 + 88 * walking), height - 189, 63, 66))


def draw_fall_opening(backend, assets, elapsed, width, height):
    backend.begin((12, 17, 24))

    def sprite(path, source, x, y, w, h, *, flip=False, angle=0.0):
        left, right = round(width * x / 266), round(width * (x + w) / 266)
        backend.image(assets / path, source, (left, height - round(3 * (y + h)), right - left, 3 * h),
                      flip, angle)

    fall = max(0, elapsed - CHILDREN_FALL)
    drop = 130 * fall ** 2
    shaft = max(0, elapsed - SURFACE_DURATION)
    camera_y = 0.0
    swing = 0.0
    if elapsed < SURFACE_DURATION:
        backend.image(assets / SURFACE_ART, (0, 0, 266, 200), (0, 0, width, height))
        if elapsed >= BRIDGE_BREAK:
            sprite(GAP_ART, (0, 0, 74, 52), 106, BRIDGE_TOP, 74, 52)
    else:
        scroll = shaft * (62 + 105 * shaft)
        backend.image(assets / SHAFT_ART, (0, round(scroll), 266, 200), (0, 0, width, height))
        # Cut on the fall with the same screen positions for both children and the deck.
        cut_drop = 130 * (SURFACE_DURATION - CHILDREN_FALL) ** 2
        camera_y = drop - cut_drop - 16 * shaft
        swing = 0.12 * sin(shaft * 13)
        for x, y, size, speed in ((62, 207, 9, 1.3), (93, 162, 5, 0.8), (180, 235, 10, 1.2),
                                  (211, 132, 8, 1.5), (176, 70, 4, 0.9)):
            sprite(WALL_ART, (0, 0, 18, 18), x, y - speed * scroll, size, size, angle=1.8 * shaft)

    if elapsed >= BRIDGE_BREAK:
        for x, depth, delay, turn in ((113, 20, 0.0, 1.0), (143, 22, 0.055, -0.72)):
            falling = max(0, elapsed - BRIDGE_BREAK - delay)
            sprite(SURFACE_ART, (x, BRIDGE_TOP, 30, depth),
                   x, BRIDGE_TOP + 123 * falling ** 2 - camera_y, 30, depth, angle=falling * turn)

    walk = (1 - cos(pi * min(1, elapsed / 0.86))) / 2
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
           x - 10, BRIDGE_TOP + drop - camera_y - hop - 20, 21, 22, angle=swing)
    sprite("characters/story/sibling.png", (0, 0, 8, 15),
           sibling_x - 4, BRIDGE_TOP + drop - camera_y - 15 - bounce, 8, 15,
           flip=True, angle=-0.27 * fall - swing)

    if 0.86 <= elapsed < 1.52:
        age = elapsed - 0.86
        frame = min(2, int(age * 5))
        sprite(DUST_ART, (frame * 24, 0, 24, 12), 130, BRIDGE_TOP - 9 + age * 13, 24, 12)
        for drift, size in ((-14, 4), (18, 3), (5, 5)):
            sprite(WALL_ART, (0, 0, 18, 18), 142 + drift * age,
                   BRIDGE_TOP + 86 * age ** 2 - 5, size, size, angle=age * drift / 3)

    dark = max(0, 1 - elapsed / 0.28, 1 - (OPENING_LEAD_IN - elapsed) / 0.17)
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
