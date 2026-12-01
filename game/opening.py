"""PLAY에서만 재생되는 배수로 붕괴 장면."""

from math import cos, pi, sin


SURFACE_DURATION = 1.92
SHAFT_DURATION = 1.18
OPENING_LEAD_IN = SURFACE_DURATION + SHAFT_DURATION
WALL_IMPACT_TIME = 0.58

SURFACE_ART = "environments/story/opening_surface.png"
GAP_ART = "environments/story/opening_gap.png"
SHAFT_ART = "environments/story/opening_shaft.png"
WALL_ART = "environments/story/opening_wall.png"
DUST_ART = "environments/story/opening_dust.png"
BRIDGE_TOP = 61
SHAFT_FADE_START = 1.76
CAMERA_FOLLOW = 1.47

# Surface crop, settling time, release time, rotation and sideways drift.
BRIDGE_SPANS = (
    (106, 13, 26, 1.31, 1.52, -1.6, -19),
    (119, 18, 20, 0.98, 1.18, 1.4, -12),
    (137, 15, 17, 0.90, 1.06, -1.8, 2),
    (152, 14, 19, 1.10, 1.34, -1.5, 13),
    (166, 14, 25, 1.35, 1.56, 1.7, 18),
)
PLAYER_SPAN, SIBLING_SPAN = BRIDGE_SPANS[1], BRIDGE_SPANS[3]


def span_motion(span, elapsed):
    _, _, _, start, release, tilt, drift = span
    duration = release - start
    sag = max(0, min(1, (elapsed - start) / duration))
    fall = max(0, elapsed - release)
    drop = 4 * sag ** 2 + 8 / duration * fall + 140 * fall ** 2
    return drift * fall, drop, tilt * (0.16 * sag + fall)


def draw_escape_surface(backend, assets, elapsed, width, height):
    backend.image(assets / SURFACE_ART, (0, 0, 266, 200), (0, 0, width, height))
    backend.image(assets / GAP_ART, (0, 0, 74, 52), (318, height - 339, 222, 156))
    walking = max(0, min(1, (elapsed - 0.20) / 1.45))
    frame = 1 + int(elapsed * 11) % 4 if 0 < walking < 1 else 0
    backend.image(assets / "characters/player/raincoat_child.png", (frame * 21, 0, 21, 22),
                  (round(565 + 88 * walking), height - 189, 63, 66))


def draw_fall_opening(backend, assets, elapsed, width, height):
    backend.begin((11, 19, 25))

    def sprite(path, source, x, y, w, h, *, flip=False, angle=0.0, alpha=255):
        left, right = round(width * x / 266), round(width * (x + w) / 266)
        backend.image(assets / path, source, (left, height - round(3 * (y + h)), right - left, 3 * h),
                      flip, angle, alpha=alpha)

    fall = max(0, elapsed - PLAYER_SPAN[4])
    sibling_fall = max(0, elapsed - SIBLING_SPAN[4])
    _, drop, _ = span_motion(PLAYER_SPAN, elapsed)
    _, sibling_drop, _ = span_motion(SIBLING_SPAN, elapsed)
    _, follow_drop, _ = span_motion(PLAYER_SPAN, CAMERA_FOLLOW)
    # The stone drops out from under their feet once each span lets go.
    drop -= 28 * fall ** 2
    sibling_drop -= 11 * sibling_fall ** 2
    follow_drop -= 28 * (CAMERA_FOLLOW - PLAYER_SPAN[4]) ** 2
    follow = max(0, elapsed - CAMERA_FOLLOW)
    camera_y = max(0, drop - follow_drop - 18 * follow) * min(1, follow / 0.30) ** 2
    for time, strength in ((0.83, 0.85), (1.06, 1.6), (1.34, 2.2)):
        age = elapsed - time
        if 0 < age < 0.18:
            camera_y += strength * sin(age * 92) * (1 - age / 0.18)

    if elapsed < SURFACE_DURATION:
        if (revealed := round(3 * camera_y)) > 0:
            backend.image(assets / SURFACE_ART, (0, 199, 266, 1), (0, 0, width, revealed))
        sprite(SURFACE_ART, (0, 0, 266, 200), 0, -camera_y, 266, 200)
        for x, w, _, start, *_ in BRIDGE_SPANS:
            if elapsed > start:
                sprite(GAP_ART, (x - 106, 0, w, 52), x, BRIDGE_TOP - camera_y, w, 52)
    shaft = max(0, elapsed - SHAFT_FADE_START)
    if shaft:
        scroll = round(52 * shaft + 88 * shaft ** 2)
        blend = min(1, shaft / (SURFACE_DURATION - SHAFT_FADE_START))
        sprite(SHAFT_ART, (0, scroll, 266, 200), 0, 0, 266, 200,
               alpha=round(255 * blend * blend * (3 - 2 * blend)))
        for x, y, size, parallax in ((64, 216, 7, 1.25), (94, 171, 5, 0.83),
                                     (194, 228, 9, 1.45), (171, 133, 4, 0.95)):
            sprite(WALL_ART, (0, 0, 18, 18), x, y - scroll * parallax, size, size,
                   angle=shaft * parallax * 3, alpha=round(245 * blend))

    for span in BRIDGE_SPANS:
        x, w, depth, start, release, tilt, _ = span
        if elapsed > start:
            dx, dy, angle = span_motion(span, elapsed)
            sprite(SURFACE_ART, (x, BRIDGE_TOP, w, depth), x + dx, BRIDGE_TOP + dy - camera_y,
                   w, depth, angle=angle)
        age = elapsed - release
        if 0 < age < 0.85:
            fade = round(255 * min(1, (0.85 - age) / 0.24))
            for offset, size, speed in ((0.18, 4, -27), (0.54, 6, 14), (0.8, 3, 39)):
                sprite(WALL_ART, (0, 0, 18, 18), x + w * offset + speed * age,
                       BRIDGE_TOP + 156 * age ** 2 + 48 * age - camera_y, size, size,
                       angle=age * tilt * offset * 7, alpha=fade)

    walk = (1 - cos(pi * min(1, elapsed / 0.86))) / 2
    recoil = min(1, max(0, (elapsed - 0.83) / 0.25))
    x = 97 + 34 * walk - 7 * recoil - 20 * fall + 3 * sin(fall * 6)
    sibling_x = 169 - 17 * walk + 9 * recoil + 18 * sibling_fall
    hop = 4 * sin(pi * max(0, min(1, (elapsed - 0.26) / 0.42)))
    frame = 0
    if fall:
        frame = 6
    elif hop > 0.1:
        frame = 5 if elapsed < 0.47 else 6
    elif elapsed < 1.08:
        frame = 1 + int(elapsed * 11) % 4
    bounce = abs(sin(elapsed * 19)) if elapsed < 1.08 else 0
    swing = min(1, fall * 5) * (0.34 + 0.28 * sin(fall * 8))
    sprite("characters/player/raincoat_child.png", (frame * 21, 0, 21, 22),
           x - 10, BRIDGE_TOP + drop - camera_y - hop - 20, 21, 22, angle=swing)
    sprite("characters/story/sibling.png", (0, 0, 8, 15),
           sibling_x - 4, BRIDGE_TOP + sibling_drop - camera_y - 15 - bounce, 8, 15,
           flip=elapsed < 0.83, angle=-0.68 * min(1, sibling_fall * 3.6))

    for start, x, drift, size in ((0.83, 144, -9, 12), (1.04, 145, 14, 22), (1.17, 121, -24, 25),
                                  (1.32, 158, 21, 28), (1.48, 173, 20, 24)):
        age = elapsed - start
        if 0 <= age < 0.74:
            frame = min(2, int(age * 4.8))
            w = size + round(age * 32)
            alpha = round(220 * min(1, (0.74 - age) / 0.34))
            sprite(DUST_ART, (frame * 24, 0, 24, 12), x + drift * age - w / 2,
                   BRIDGE_TOP - w // 4 - camera_y + 45 * age ** 2, w, w // 2, alpha=alpha)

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
