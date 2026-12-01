"""Lantern room sprites and the light overlay, drawn at integer scale."""

from math import atan2, ceil, floor, hypot, pi, sin, tau
from pathlib import Path

from game.camera import Camera
from game.lantern_room import light_span
from game.opening import OPENING_LEAD_IN, SHAFT_ART, WALL_IMPACT_TIME, draw_fall_opening, draw_wall_impact


ASSETS = Path(__file__).resolve().parents[1] / "assets"
HINT_FONT = ASSETS / "ui/fonts/GowunBatang-Hints.ttf"
DARKNESS_MASK = ASSETS / "environments/stage_01/lantern_darkness.png"
MASK_SIZE = 221
CHAIN_FRAMES = 8
CHAIN_FRAME_TRAVEL = 1.5
CORRIDOR_FLOOR = 48
FLOOR_BLEND = 32
BACKDROP_BLEND = 24
ENTRY_REVEAL = 12
DEATH_KICK = ((4, -1), (-3, 1), (2, -1), (-1, 0))
TRAP_KICKS = {
    "boulder": ((0, -8), (0, 4), (-2, -2), (1, 0)),
    "ram": ((-9, 0), (5, 0), (-3, 1), (1, 0)),
    "spears": ((0, 6), (2, -3), (-1, 2), (0, -1)),
}
DEATH_FRAME_STARTS = (0, 0.08, 0.16, 0.25, 0.35, 0.50)
DEATH_FADE_START = 0.55
FIRE_FRAMES = (0, 1, 2, 1, 3, 2)
FIRE_ATLAS = "props/beacon_fire.png"
WAKE_FRAME_STARTS = (0.55, 0.68, 0.81, 0.94, 1.07, 1.22, 1.36, 1.50, 1.64, 1.79, 1.94)
WAKE_IDLE_TIME = 2.09


def draw_darkness(backend, camera, x, y, radius):
    lit_area = camera.screen_rect(x - radius, y - radius, 2 * radius, 2 * radius)
    left, bottom, width, height = lit_area
    right, top = left + width, bottom + height
    screen_w, screen_h = camera.width, camera.height
    left, right = (max(0, min(screen_w, edge)) for edge in (left, right))
    bottom, top = (max(0, min(screen_h, edge)) for edge in (bottom, top))
    for bounds in ((0, 0, screen_w, bottom), (0, top, screen_w, screen_h - top),
                   (0, bottom, left, top - bottom), (right, bottom, screen_w - right, top - bottom)):
        if bounds[2] and bounds[3]:
            backend.overlay(bounds, (0, 0, 0, 255))
    backend.image(DARKNESS_MASK, (0, 0, MASK_SIZE, MASK_SIZE), lit_area)


def draw_combined_darkness(backend, camera, lights):
    x, y, radius = lights[0]
    # A lamp across the room should not change the orb's mask as it comes into view.
    separate = all(abs(x - lx) >= radius + lr or abs(y - ly) >= radius + lr
                   for lx, ly, lr in lights[1:])
    if separate:
        lights = lights[1:]
    for fraction, alpha in ((1, 255), (0.87, 117), (0.68, 62), (0.42, 26)):
        for row in range(camera.world_height):
            spans = [span for light in lights if (span := light_span(light, row, fraction))]
            if separate and row < y + radius and row + 1 > y - radius:
                spans.append((x - radius, x + radius))
            cursor = 0
            for left, right in sorted(spans) + [(camera.world_width, camera.world_width)]:
                edge = min(camera.world_width, left)
                if edge > cursor:
                    backend.overlay(camera.screen_rect(cursor, row, edge - cursor, 1), (0, 0, 0, alpha))
                cursor = max(cursor, right)
    if separate:
        backend.image(DARKNESS_MASK, (0, 0, MASK_SIZE, MASK_SIZE),
                      camera.screen_rect(x - radius, y - radius, 2 * radius, 2 * radius))


def draw_projector_beam(backend, camera, x, y, target_x, target_y, color):
    dx, dy = target_x - x, target_y - y
    length = hypot(dx, dy)
    if length < 1:
        return
    # A faint cone through the air marks aim. The illuminated surface is handled by the light mask.
    for spread, alpha in ((9, 13), (4, 19)):
        nx, ny = -dy / length * spread, dx / length * spread
        points = ((x, y), (target_x + nx, target_y + ny), (target_x - nx, target_y - ny))
        for row in range(floor(min(p[1] for p in points)), ceil(max(p[1] for p in points))):
            sample = row + 0.5
            edges = [ax + (bx - ax) * (sample - ay) / (by - ay)
                     for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1])
                     if min(ay, by) <= sample < max(ay, by)]
            if len(edges) == 2:
                left, right = sorted(edges)
                backend.overlay(camera.screen_rect(left, row, right - left, 1), (*color, alpha))


def exit_hint(room):
    unlit = [beacon for name, (beacon, _) in room.beacons.items() if name not in room.lit_beacons]
    if unlit:
        if all(beacon.properties.get("socket") for beacon in unlit) and not any(
                room.socket and room.socket.name == beacon.properties["socket"] for beacon in unlit):
            action = "받침대에 구슬을 두고 등잔 앞에서 E를 누르자."
        elif all(beacon.properties.get("beam") for beacon in unlit):
            action = "투광기로 등잔을 비춘 뒤 가까이서 E를 누르자."
        else:
            action = "빛이 닿은 등잔 앞에서 E를 눌러 켜자."
        return f"아직 꺼진 등잔이 {len(unlit)}개 남았다.", action
    if remaining := len(room.keys) - len(room.collected):
        return f"아직 찾지 못한 열쇠가 {remaining}개 남았다.", "빛을 옮겨 어두운 길을 살펴보자."
    if any(not room.receiver_lit(receiver) for receiver in room.receivers):
        return "수광부에 빛이 닿지 않는다.", "투광기를 돌려 수광부를 비추자."
    if room.exit_socket and room.socket is not room.exit_socket:
        return "받침대가 비어 있다.", "구슬을 마지막 받침대에 놓자."
    if room.chain_winch and not room.chain_returned:
        return "동생의 길이 어둠에 잠겼다.", "가운데 발판 아래에서 동생에게 신호를 보내자."
    if room.exit.properties.get("waitSibling"):
        return "동생이 아직 건너는 중이다.", "빛을 남겨 두고 문턱에서 기다리자."
    if room.exit.properties.get("carry") and not room.carrying_lantern:
        return "구슬이 뒤에 남아 있다.", "구슬을 다시 품고 길을 나서자."
    return None


def chain_hint(room, target):
    if room.chain_started is None:
        return "구슬을 들고 동생 쪽으로 다가가자."
    if not room.chain_latched:
        return "돌턱이 위로 올라갈 때 가운데 발판으로 뛰자."
    if room.chain_reply_progress < 1:
        return None
    if not room.chain_returned:
        if target is room.chain_reply:
            return "E  동생에게 신호 보내기"
        if room.y >= room.chain_reply.y - 4 and not room.carrying_lantern:
            return "신호창에 비출 구슬을 가져오자."
        return "가운데 발판 아래로 내려가 신호창을 찾자."
    if room.y > room.chain_reply.y - 20 and room.x < room.chain_reply.x + 48:
        return "사슬이 풀린다. 오른쪽 돌턱으로 올라가자!"
    return None


def draw_beacon_fire(sprite, x, wick, elapsed):
    frame = FIRE_FRAMES[int(elapsed * 11) % len(FIRE_FRAMES)]
    sprite(FIRE_ATLAS, (frame * 12, 0, 12, 12), x - 6, wick - 12, 12, 12)
    for index, drift in enumerate((-5, 2, 6)):
        age = (elapsed + index * 0.31) % 0.94 / 0.94
        ember = int(age * 4)
        sprite(FIRE_ATLAS, (ember * 12, 12, 4, 4),
               x - 2 + round(drift * age), wick - 7 - round(17 * age), 4, 4)


class LanternView:
    def __init__(self, room, width, height):
        self.room = room
        self.camera = Camera(room.data.width, room.data.height, width, height, scale=3)
        self.intro = None
        self.entry_x = None
        if room.walk_through:
            self.camera.focus(room.x, room.y)

    def follow_player(self, direction, dt):
        room, camera = self.room, self.camera
        riding = room.escape_elapsed is not None and room.escape_elapsed < room.ESCAPE_RIDE_TIME
        camera.follow(room.x, room.y, 0 if riding else direction, dt)
        if riding:
            target_y = room.y - camera.view[3] * 0.50
            camera.set_position(camera.x, camera.y + (target_y - camera.y) * min(1, 7 * dt))

    def draw(self, backend):
        if self.intro is not None and self.intro < 0:
            draw_fall_opening(backend, ASSETS, self.intro + OPENING_LEAD_IN,
                              self.camera.width, self.camera.height)
            return
        room = self.room
        reveal = 1.0
        if self.entry_x is not None:
            reveal = max(0, min(1, (room.x - self.entry_x) / ENTRY_REVEAL))
            if reveal == 1:
                self.entry_x = None
        entry_alpha = round(255 * reveal)
        death = room.death_elapsed
        kicks = TRAP_KICKS.get(room.death_impact, DEATH_KICK)
        kick = int(death * 32) if death is not None else len(kicks)
        self.camera.render_offset = kicks[kick] if kick < len(kicks) else (0, 0)
        if self.intro is not None and 0 <= (impact := self.intro - WALL_IMPACT_TIME) < 0.16:
            self.camera.render_offset = (0, round(4 * sin(impact * 69) * (1 - impact / 0.16)))

        def rect(x, y, w, h, color, filled=True):
            backend.rectangle(self.camera.screen_rect(x, y, w, h), color, filled)

        def sprite(path, source, x, y, width, height, flip=False, angle=0.0, *, alpha=255):
            if not alpha:
                return
            destination = self.camera.screen_rect(x, y, width, height)
            if alpha == 255:
                backend.image(ASSETS / path, source, destination, flip, angle)
            else:
                backend.image(ASSETS / path, source, destination, flip, angle, alpha=alpha)

        def ledge(path, platform, tile_height, material=None, corridor=False):
            x, end = round(platform.x), round(platform.x + platform.width)
            entry = room.start.x + CORRIDOR_FLOOR
            leave = room.exit.x - CORRIDOR_FLOOR
            while x < end:
                anchor, stop = round(platform.x), end
                if corridor:
                    if x < entry:
                        anchor, stop = round(room.start.x), min(stop, round(entry))
                    elif x >= leave:
                        anchor = round(room.exit.x)
                    else:
                        stop = min(stop, round(leave))
                offset = (x - anchor) % 16
                width = min(16 - offset, stop - x)
                alpha = 0
                if material and entry <= x < leave:
                    edge = min(x - entry, leave - x)
                    if edge < FLOOR_BLEND or leave - x - width < FLOOR_BLEND:
                        width = min(4, width)
                    edge = min(x + width / 2 - entry, leave - x - width / 2)
                    alpha = round(255 * min(1, edge / FLOOR_BLEND))
                source = (offset, 0, width, tile_height)
                if alpha < 255:
                    sprite(path, source, x, platform.y, width, platform.height)
                if alpha:
                    sprite(material, source, x, platform.y, width, platform.height, alpha=alpha)
                x += width

        def spears(trap, height, alpha=255):
            floor_y = trap.y + trap.height
            if height:
                rows = max(1, round(20 * height / trap.height))
                sprite("props/rust_spears.png", (24, 0, 24, rows),
                       trap.x, floor_y - height, trap.width, height, alpha=alpha)
            sprite("props/rust_spears.png", (0, 0, 24, 6), trap.x - 1, floor_y, trap.width + 2, 3, alpha=alpha)

        def draw_chain(x, start_y, end_y, alpha=255):
            for y in range(start_y, end_y, 16):
                links = min(16, end_y - y)
                sprite("props/hoist_anchor.png", (32, 0, 7, links), x - 3, y, 7, links, alpha=alpha)

        def lift_cabin(x, roof_y, chain_top, alpha=255):
            draw_chain(x, chain_top, roof_y + 2, alpha)
            sprite("props/escape_winch.png", (22, 0, 24, 26), x - 12, roof_y, 24, 29, alpha=alpha)

        def draw_chamber():
            chamber = room.chamber
            sprite('props/rotating_room_frame.png', (0, 0, 160, 160),
                   chamber.x - chamber.frame_size / 2, chamber.y - chamber.frame_size / 2,
                   chamber.frame_size, chamber.frame_size, angle=-chamber.angle)
            for part in room.rotating_platforms:
                vertical = part.height > part.width
                length = part.height if vertical else part.width
                thickness = part.width if vertical else part.height
                for offset in range(0, int(length), 16):
                    width = min(16, int(length) - offset)
                    x = part.x + (part.width / 2 if vertical else offset + width / 2)
                    y = part.y + (offset + width / 2 if vertical else part.height / 2)
                    cx, cy = chamber.animated_point(x, y, original=True)
                    sprite('tiles/lantern_ledge.png', (0, 0, width, 5),
                           cx - width / 2, cy - thickness / 2, width, thickness,
                           angle=-chamber.angle - (tau / 4 if vertical else 0))

        def draw_key(index, key):
            if index in room.collected:
                return
            cx, cy = key.x + key.width / 2, key.y + key.height - 5
            angle = 0
            if room.chamber and key.properties.get('rotates'):
                cy = key.y + key.height / 2
                cx, cy = room.chamber.animated_point(cx, cy)
                angle = -room.chamber.angle
            sprite('props/brass_key.png', (0, 0, 14, 10), cx - 7, cy - 5, 14, 10, angle=angle)

        story = room.walk_through
        backend.begin(room.data.background)
        if not story:
            sprite("environments/stage_01/pump_hall.png", (0, 0, 264, 200), 0, 0, room.data.width, room.data.height)
        for part in room.data.sprites:
            if part.visual_role == "backdrop":
                backend.image(part.image, part.source,
                              self.camera.screen_rect(part.x, part.y, part.width, part.height))
            elif part.visual_role == "blended_backdrop":
                _, _, width, height = part.source
                corridor = next((s for s in room.data.sprites if s.visual_role == "backdrop"
                                 and s.x <= part.x < s.x + s.width), None)
                if corridor:
                    x = corridor.x + corridor.width
                    extension = min(corridor.width, round(part.x + BACKDROP_BLEND - x))
                    if extension > 0:
                        sprite(corridor.image, (corridor.source[2] - extension, 0, extension, corridor.source[3]),
                               x, corridor.y, extension, corridor.height, flip=True)
                sprite(part.image, (BACKDROP_BLEND, 0, width - BACKDROP_BLEND, height),
                       part.x + BACKDROP_BLEND, part.y, part.width - BACKDROP_BLEND, part.height)
                for i in range(0, BACKDROP_BLEND, 3):
                    alpha = round(255 * (1 - (i + 1.5) / BACKDROP_BLEND))
                    left = BACKDROP_BLEND - i - 3
                    sprite(part.image, (left, 0, 3, height),
                           part.x + left, part.y, 3, part.height, alpha=alpha)
                    sprite(part.image, (width - i - 3, 0, 3, height),
                           part.x + part.width + i, part.y, 3, part.height, flip=True, alpha=alpha)
            elif part.visual_role in ("hoist_chain", "hoist_gears"):
                sx, sy, sw, sh = part.source
                distance = room.rail.distance_at(room.rail_elapsed)
                frame = int(distance / CHAIN_FRAME_TRAVEL) % CHAIN_FRAMES
                x, y, w, h = self.camera.screen_rect(part.x, part.y, part.width, part.height)
                if part.visual_role == "hoist_chain":
                    recent = room.rail.distance_at(max(0.0, room.rail_elapsed - 0.12))
                    tension = min(1.0, abs(distance - recent) / 2.5)
                    y += round(2 * sin(tau * distance / 21) * tension)
                backend.image(part.image, (sx + frame * sw, sy, sw, sh), (x, y, w, h))
        if room.chamber:
            draw_chamber()
        for trap in room.drop_traps:
            age = room.elapsed - room.drop_started.get(trap.name, room.elapsed)
            if block := room.trap_block(trap):
                sprite("props/falling_boulder.png", (0, 0, 32, 28),
                       block.x, block.y, block.width, block.height)
            if 0 < age < room.DROP_WARNING:
                sprite("props/dungeon_traps.png", (72, 0, 24, 16),
                       trap.x + 4, trap.properties["floor"] - 24 + age * 64, 10, 6)
        for trap in room.ram_traps:
            block = room.ram_block(trap)
            flip = trap.properties["distance"] > 0
            age = room.elapsed - room.drop_started.get(trap.name, room.elapsed)
            warning = 0 < age < room.RAM_WARNING
            tremor = int(age * 28) % 2 * (1 if flip else -1) if warning else 0
            sprite("props/side_ram.png", (0, 0, 20, 16), block.x + tremor, block.y,
                   block.width, block.height, flip=flip)
            sprite("props/side_ram.png", (20, 0, 20, 16), trap.x, trap.y, trap.width, trap.height)
            if warning:
                edge = trap.x + trap.width if flip else trap.x - 6
                sprite("props/dungeon_traps.png", (72, 0, 24, 16), edge, trap.y + 4, 6, 5)
        stone = "environments/story/stone.png" if story else "tiles/stone_ledge.png"
        floor_art = room.data.properties.get("floorArt")
        if chain := room.chain_winch:
            gate = room.chain_gate
            draw_chain(round(gate.x + gate.width / 2), 14, round(gate.y) + 2)
            ledge(stone, gate, 16)
            chain_x, chain_y, _ = room.rail.at(room.rail_elapsed)
            cx, cy = round(chain_x), round(chain_y)
            draw_chain(cx, 14, cy - 16)
            sprite("props/hoist_anchor.png", (0, 0, 32, 18), cx - 11, 6, 22, 12)
            sprite("props/escape_winch.png", (0, 0, 22, 22), chain.x - 3, chain.y - 20, 13, 13,
                   angle=-0.5 if room.chain_started is not None else 0)
            lever = room.chain_lever
            progress = room.chain_reply_progress
            sprite("props/escape_winch.png", (0, 0, 22, 22), lever.x - 8, lever.y - 16, 16, 16,
                   angle=-0.66 * min(1, progress / 0.16))
            reply = room.chain_reply
            opening = min(1, progress / 0.26)
            travel = max(0, min(1, (progress - 0.18) / 0.58))
            h = round(11 * travel * travel * (3 - 2 * travel))
            rise = round(16 * h / 11)
            settle = round(2 * sin(pi * max(0, (progress - 0.76) / 0.24)))
            draw_chain(reply.x, int(lever.y) + 2, int(reply.y) - rise - settle - 1)
            if h:
                sprite("props/lens_receiver.png", (9 if room.chain_returned else 0, 0, 9, h),
                       reply.x - 6, reply.y - rise - settle - 1, 13, rise)
            beam_x, beam_y, _ = room.chain_beam
            sprite("props/lens_receiver.png", (9 if room.chain_returned else 0, 0, 9, 11),
                   beam_x - 4, beam_y - 14, 9, 11)
        for ground in room.ground:
            ledge(stone, ground, 16, floor_art, corridor=story and ground.y == room.start.y)
        if chain:
            slide = round(7 * opening)
            for x in (reply.x - 7 - slide, reply.x + 1 + slide):
                sprite(stone, (0, 0, 7, 4), x, reply.y - 3, 7, 4)
            if 0.17 < progress < 0.59:
                dust = (progress - 0.17) / 0.42
                sprite("props/dungeon_traps.png", (72, 0, 24, 16), reply.x - 10, reply.y - 8 - 7 * dust,
                       20, 7, alpha=round(180 * (1 - dust)))
        for p in room.platforms:
            ledge(stone if story else "tiles/lantern_ledge.png", p, 5, floor_art)
        for slab in room.brittle_ledges:
            age = room.elapsed - room.cracked_at.get(slab, room.elapsed)
            if age < room.CRUMBLE_DELAY:
                shake = int(age * 30) % 2
                sprite("props/dungeon_traps.png", (48, 0, 24, 7),
                       slab.x, slab.y + shake, slab.width, slab.height)
            elif (fall := age - room.CRUMBLE_DELAY) < 0.34:
                sprite("props/dungeon_traps.png", (72, 0, 24, 16),
                       slab.x, slab.y + 240 * fall * fall, slab.width, 9)
        for trap in room.drop_traps:
            floor_y = trap.properties["floor"]
            since_impact = (room.elapsed - room.drop_started.get(trap.name, room.elapsed)
                            - room.DROP_WARNING - room.DROP_FALL)
            if 0 <= since_impact < 0.20:
                spread = round(36 * since_impact)
                lift = round(18 * since_impact * (1 - since_impact / 0.20))
                for x in (trap.x - 5 - spread, trap.x + trap.width - 2 + spread):
                    sprite("props/dungeon_traps.png", (72, 0, 24, 16),
                           x, floor_y - 5 - lift, 7, 5)
            if 0 <= (crumbled := since_impact - room.DROP_HOLD) < 0.54:
                fade = round(255 * (1 - crumbled / 0.54))
                for index, (start, speed, lift) in enumerate(((0.10, -23, 14), (0.42, -7, 25),
                                                              (0.62, 14, 20), (0.83, 29, 12))):
                    x = trap.x + start * trap.width + speed * crumbled
                    bounce = max(0, lift * crumbled - 50 * crumbled ** 2)
                    if index < 2:
                        source = (1, 7, 13, 14) if index == 0 else (15, 5, 15, 16)
                        sprite("props/falling_boulder.png", source, x, floor_y - 10 - bounce,
                               11, 10, angle=(index * 2 - 1) * crumbled * 4, alpha=fade)
                    else:
                        sprite("props/dungeon_traps.png", (72, 0, 24, 16),
                               x, floor_y - 5 - bounce, 8, 5, flip=index == 2, alpha=fade)
        for plate in room.plates:
            pressed = plate.name in room.pressed_plates
            sprite("props/pressure_treadle.png", (3, 13, 26, 11),
                   plate.x + plate.width / 2 - 13, plate.y - (1 if pressed else 3), 26, 11)
        if trap := room.spear_trap:
            floor_y = trap.y + trap.height
            plate_x = trap.properties["plateX"]
            spears(trap, round(room.spear_height), entry_alpha)
            pressed = room.spear_plate_pressed
            sprite("props/pressure_treadle.png", (3, 13, 26, 11),
                   plate_x - 5, floor_y - (1 if pressed else 3), 10, 4, alpha=entry_alpha)
            if room.sibling_hop is not None and (age := room.elapsed - room.sibling_hop) < 0.13:
                sprite("props/dungeon_traps.png", (72, 0, 24, 16),
                       trap.x - 2, floor_y - 4 - age * 32, 12, 4)
        for trap in room.timed_spears:
            phase = room.spear_phase(trap)
            if phase is None:
                continue
            spears(trap, room.timed_spear_height(trap))
            if 0.24 <= phase < 0.42:
                sprite("props/dungeon_traps.png", (72, 0, 24, 16),
                       trap.x, trap.y + trap.height - 4 - (phase - 0.24) * 26, trap.width, 4)
        for part in room.data.sprites:
            if part.visual_role not in ("hoist_chain", "hoist_gears", "backdrop", "blended_backdrop",
                                        "rotating_frame", "room_crank"):
                backend.image(part.image, part.source,
                              self.camera.screen_rect(part.x, part.y, part.width, part.height))
        for prop in room.props:
            if ram_name := prop.properties.get("opensAfterRam"):
                y = prop.y - prop.height if room.grille_open(ram_name) else prop.y
                sprite("props/side_ram.png", (20, 0, 20, 16), prop.x, y, prop.width, prop.height)
            elif prop.kind == "Wall":
                ledge(stone, prop, 16)
            else:
                rect(prop.x, prop.y, prop.width, prop.height, (121, 88, 61))
                rect(prop.x, prop.y, prop.width, prop.height, (196, 151, 102), False)
        if crate := room.crate:
            sprite("props/cargo_crate.png", (0, 0, 16, 16), crate.x, crate.y, crate.width, crate.height)
        for index, key in enumerate(room.keys):
            draw_key(index, key)

        door = room.exit
        door_open = room.complete or (bool(room.exit_socket or room.beacons or room.switch_relays) and room.exit_ready)
        locked = room.story_door_closed
        if not story or locked:
            sprite("props/exit_door.png", (13 if door_open else 0, 0, 13, 24),
                   door.x, door.y, door.width, door.height)
        for socket in room.sockets:
            if story and socket is room.initial_socket:
                continue
            sprite("props/lantern_socket.png", (0, 0, 10, 7), socket.x - 5, socket.y - 7, 10, 7)
            if socket.properties.get("releaseInLight"):
                open_cell = 9 if room.receiver_lit(socket) else 0
                sprite("props/lens_receiver.png", (open_cell, 0, 9, 11), socket.x + 6, socket.y - 11, 9, 11)
        if not story:
            for fixture in room.fixtures:
                sprite("props/light_orb.png", (7, 0, 7, 9), fixture.x - 3, fixture.y - 4, 7, 9)
        for chute in room.chutes:
            sprite("props/lantern_chute.png", (0, 0, 14, 15), chute.x - 7, chute.y - 15, 14, 15)
        for valve in room.valves:
            socket, flood = room.valve_links[valve.name]
            frame = 12 if room.socket is socket else 0
            if room.drained == flood:
                frame = 24
            sprite("props/drain_valve.png", (frame, 0, 12, 14),
                   valve.x - 6, valve.y - 14, 12, 14)
        for switch in room.switches:
            sprite("props/projector_stand.png", (0, 0, 15, 16), switch.x - 7, switch.y - 16, 15, 16)
            if relay := room.switch_relays.get(switch.name):
                sprite("props/lens_receiver.png", (9 if room.relay_lit(switch) else 0, 0, 9, 11),
                       relay.x - 4, relay.y - 5, 9, 11)
        for receiver in room.receivers:
            sprite("props/lens_receiver.png", (9 if room.receiver_lit(receiver) else 0, 0, 9, 11),
                   receiver.x - 4, receiver.y - 5, 9, 11)
        for name, (beacon, _) in room.lamps.items():
            frame = 11 if beacon.kind == "FixedLamp" or name in room.lit_beacons else 0
            top = 5 if frame else 0
            sprite("props/vault_beacon.png", (frame, top, 11, 14 - top),
                   beacon.x - 5, beacon.y - 14 + top, 11, 14 - top)
        if not story or locked:
            for i, name in enumerate(room.beacons):
                frame = 11 if name in room.lit_beacons else 0
                sprite("props/vault_beacon.png", (frame + 4, 4, 3, 3),
                       door.x - 2 + i % 3 * 6, door.y - 9 + i // 3 * 4, 3, 3)

        for flood in room.floods:
            depth = round(room.water_depth(flood))
            if not depth:
                continue
            surface = flood.y + flood.height - depth
            ripple = int(room.elapsed * 5) % 2 * 16
            rim = min(3, depth)
            for offset in range(0, int(flood.width), 16):
                width = min(16, int(flood.width) - offset)
                x = flood.x + offset
                sprite("environments/stage_06/reservoir_water.png", (ripple, 0, width, rim),
                       x, surface, width, rim)
                if depth > rim:
                    sprite("environments/stage_06/reservoir_water.png", (ripple, 3, width, 5),
                           x, surface + rim, width, depth - rim)

        if story and room.data.properties.get("stage") == 1:
            draw_wall_impact(sprite, room.start.x + 22, room.start.y, self.intro)
        if room.sibling:
            bob = bool(room.sibling_travel) and int(room.elapsed * 12) % 2
            sprite("characters/story/sibling.png", (0, 0, 8, 15),
                   round(room.sibling_x) - 4, round(room.sibling_y) - 15 - bob, 8, 15,
                   flip=room.sibling_travel < 0 or (not room.sibling_travel and room.sibling_x > room.x),
                   angle=0.14 if room.sibling_hop is not None else 0.0, alpha=entry_alpha)
        if winch := room.escape_winch:
            sprite("props/escape_winch.png", (0, 0, 22, 22), winch.x + 2, winch.y - 17, 15, 15,
                   angle=-0.70 if room.exit_ready else 0)
            lift_x = winch.properties["liftX"]
            cabin_roof = room.escape_lift_y - 26
            sprite("props/hoist_anchor.png", (0, 0, 32, 18), lift_x - 17, 7, 34, 18)
            lift_cabin(lift_x, cabin_roof, 20)
        lx, ly, radius = room.light
        left, top, width, height = self.camera.view
        room_light = min(reveal, max(0, (room.exit.x - room.x) / 48)) if chain else reveal
        visible_lights = (room.light, *((x, y, r * room_light) for x, y, r in room.lights[1:]
                          if room_light and left < x + r * room_light and x - r * room_light < left + width
                          and top < y + r * room_light and y - r * room_light < top + height))
        if len(visible_lights) > 1:
            draw_combined_darkness(backend, self.camera, visible_lights)
        else:
            draw_darkness(backend, self.camera, lx, ly, radius)
        if room.escape_winch and 0 < (progress := room.escape_signal) < 1:
            spark_x = lx + (room.sibling_x - lx) * progress
            spark_y = ly + (room.sibling_y - 12 - ly) * progress
            sprite("props/light_orb.png", (0, 0, 7, 7), spark_x - 2, spark_y - 2, 5, 5)
        for i, (name, (beacon, _)) in enumerate(room.lamps.items()):
            if beacon.kind == "FixedLamp" or name in room.lit_beacons:
                draw_beacon_fire(sprite, beacon.x, beacon.y - 9, room.elapsed + i * 0.16)
        if room.chamber and room.rotation_control:
            draw_chamber()
            for platform in room.platforms:
                ledge('tiles/lantern_ledge.png', platform, 5)
            sprite('props/exit_door.png', (13 if door_open else 0, 0, 13, 24),
                   door.x, door.y, door.width, door.height)
            for socket in room.sockets:
                sprite('props/lantern_socket.png', (0, 0, 10, 7), socket.x-5, socket.y-7, 10, 7)
            for index, key in enumerate(room.keys):
                draw_key(index, key)
        for crank in room.cranks:
            sprite('props/room_handwheel_base.png', (0, 0, 24, 3),
                   crank.x - 12, crank.y - 24, 24, 3)
            sprite('props/room_handwheel_rotor.png', (0, 0, 24, 24),
                   crank.x - 12, crank.y - 48, 24, 24, angle=-room.chamber.angle)
        for projector, (target_x, target_y, _) in zip(room.projectors, room.projected_lights):
            x, y = projector.x, projector.y
            copper = x < room.start.x
            color = (209, 155, 103) if copper else (155, 183, 205)
            head = "props/projector_head_copper.png" if copper else "props/projector_head_silver.png"
            draw_projector_beam(backend, self.camera, x, y - 13, target_x, target_y, color)
            sprite("props/projector_stand.png", (0, 0, 15, 16), x - 7, y - 16, 15, 16)
            angle = atan2(y - 13 - target_y, target_x - x)
            sprite(head, (0, 0, 18, 12), x - 9, y - 19, 18, 12, angle=angle)
        if chain:
            sprite("props/chain_lamp.png", (0, 0, 15, 24), cx - 7, cy - 17, 15, 24)
            if room.chain_reply_progress == 1 and not room.chain_returned:
                pulse = round(140 + 80 * sin(room.elapsed * 5.5))
                sprite("props/light_orb.png", (16, 2, 3, 3), reply.x - 1, reply.y - 11, 3, 3, alpha=pulse)
        elif room.rail:
            rx, ry, _ = room.lights[1]
            sprite("props/chain_carriage.png", (0, 0, 13, 13), round(rx) - 6, round(ry) - 6, 13, 13)

        shaft_alpha = 0
        if winch and (ride := room.escape_elapsed):
            remaining = room.ESCAPE_RIDE_TIME - ride
            blend = max(0, min(1, (ride - 0.55) / 0.42, (remaining - 0.45) / 0.52))
            shaft_alpha = round(255 * blend * blend * (3 - 2 * blend))
            if shaft_alpha:
                scroll = round(232 * remaining / room.ESCAPE_RIDE_TIME)
                backend.image(ASSETS / SHAFT_ART, (0, scroll, 266, 200),
                              (0, 0, self.camera.width, self.camera.height), alpha=shaft_alpha)
                lift_cabin(lift_x, cabin_roof, floor(self.camera.y), shaft_alpha)

        x, y = round(room.x), round(room.y)
        if death is not None:
            frame = sum(death >= start for start in DEATH_FRAME_STARTS[1:])
            sheet = "characters/player/raincoat_child_shadow_death.png"
        else:
            sheet = "characters/player/raincoat_child.png"
            if not room.grounded:
                frame = 5 if room.vy < 0 else 6
            elif room.walk_time:
                frame = 1 + int(room.walk_time * 12) % 4
            else:
                frame = 0
        if self.intro is not None and self.intro < WAKE_IDLE_TIME:
            pose = sum(self.intro >= mark for mark in WAKE_FRAME_STARTS)
            sprite("characters/story/wake.png", (pose * 24, 0, 24, 22), x - 12, y - 20, 24, 22)
        else:
            sprite(sheet, (frame * 21, 0, 21, 22), x - 10, y - 20, 21, 22, flip=room.facing < 0)

        if room.carrying_lantern:
            if death is None or death < DEATH_FRAME_STARTS[1]:
                sprite("props/light_orb.png", (16, 2, 3, 3),
                       round(lx) - 1, round(ly) - 1, 3, 3)
        else:
            sprite("props/light_orb.png", (0, 0, 7, 7), round(lx) - 3, round(ly) - 3, 7, 7,
                   alpha=255 - shaft_alpha)
        target = room.interaction() if self.intro is None else None
        if target:
            sx, sy = target.x - 2, target.y - 22
            if target.kind == 'RoomCrank':
                sy = target.y - 64
            if relay := room.switch_relays.get(target.name):
                sy = min(sy, relay.y - 15)
            rect(sx - 2, sy - 2, 8, 9, (20, 19, 29))
            rect(sx, sy, 1, 5, (255, 221, 170))
            for offset in (0, 2, 4):
                rect(sx, sy + offset, 3, 1, (255, 221, 170))

        hint_x = room.escape_winch.properties["liftX"] if room.escape_winch else door.x + door.width / 2
        hint_y = room.escape_winch.y if room.escape_winch else door.y + door.height
        if (locked and self.intro is None and death is None and room.respawn_elapsed is None
                and abs(room.x - hint_x) <= 29 and abs(room.y - hint_y) <= 23
                and (hint := exit_hint(room))):
            x, y, _, _ = self.camera.screen_rect(hint_x, hint_y - 24, 0, 0)
            panel_width = 432
            margin = panel_width // 2 + 12
            x = max(margin, min(self.camera.width - margin, x))
            y = min(y + 16, self.camera.height - 78)
            backend.overlay((x - panel_width // 2, y, panel_width, 64), (11, 14, 21, 229))
            backend.text(HINT_FONT, 22, hint[0], x, y + 43, (235, 218, 183))
            backend.text(HINT_FONT, 18, hint[1], x, y + 19, (207, 211, 215))
        elif chain and death is None and room.respawn_elapsed is None and (cue := chain_hint(room, target)):
            width = min(480, self.camera.width - 48)
            x = self.camera.width // 2
            backend.overlay((x - width // 2, 30, width, 36), (11, 14, 21, 208))
            backend.text(HINT_FONT, 19, cue, x, 48, (235, 218, 183))

        if self.intro is not None and self.intro < 0.55:
            backend.overlay((0, 0, self.camera.width, self.camera.height),
                            (0, 0, 0, round(255 * (1 - self.intro / 0.55))))
        elif death is not None and death >= DEATH_FADE_START:
            fade = (death - DEATH_FADE_START) / (room.DEATH_DURATION - DEATH_FADE_START)
            backend.overlay((0, 0, self.camera.width, self.camera.height), (0, 0, 0, round(255 * fade)))
        elif room.respawn_elapsed is not None:
            fade = 1 - room.respawn_elapsed / room.RESPAWN_DURATION
            backend.overlay((0, 0, self.camera.width, self.camera.height), (0, 0, 0, round(255 * fade)))
