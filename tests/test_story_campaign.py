import unittest
from unittest.mock import Mock, patch

from game import app
from game.app import STAGES, walk_into_room
from game.lantern_room import LanternRoom
from game.lantern_view import LanternView
from game.map_loader import load_map
from game.pico2d_backend import InputEvent


ROUTES = {
    1: "70 j110 w30 134 j166 w30 225",
    2: ("11 w40 j40 w26 42 w65 81 119 137 w35 158 e 134 j113 w40 124 j145 w40 171 "
        "134 w40 162 e 174 j199 w40 198 j221 w40 238 j269 w40 273"),
    3: "30 w55 75 j113 w45 120 j145 w45 157 181 w45 196 j225 w45 216 234 j264 w45 305",
    4: "49 j81 w40 102 j133 w45 147 j178 w45 202 j238 w45 246 j275 w55 305",
    5: "172 e 186 w30 207 w40 247 w45 295 254 e 309 j337 w42 j363 w42 365 j387 w45 412 j446 w35",
    6: ("66 j95 w35 111 j142 w40 146 j172 w40 173 j197 w35 173 w35 212 w55 "
        "253 w50 264 282 284 j310 w40 312 j344 w40 385 408 w44 438"),
    7: ("83 j108 w35 133 151 w45 163 174 e w50 214 w50 282 162 292 j313 w40 304 j273 "
        "w40 277 j302 w40 305 j278 w40 267 289 j325 w40 348 w40 365 j395 w40 413 j442 w36 458 w44 488"),
    8: ("110 j141 w40 148 j179 w40 201 j237 w40 216 w40 225 w40 e 272 j290 w50 223 e "
        "209 w55 290 j316 w40 j345 w40 j377 w40 390 j423 w40 431 j465 w75 469 w44 493 j523 w36"),
    9: ("148 167 w120 176 j208 w40 224 e 240 w28 218 e 235 j254 w35 j279 w35 "
        "291 j330 w38 346 j381 w40 425"),
    10: ("37 w56 106 121 w40 139 w35 166 e 137 j118 w40 126 j146 w40 215 "
         "243 w44 279 w44 308 j337 w310 450 616"),
}


class StoryCampaignTest(unittest.TestCase):
    def test_attic_jump_clears_the_overhead_pier(self):
        room = LanternRoom(load_map(STAGES[3]))
        room.x, room.y, room.socket = 312, 128, None
        for tick in range(14):
            room.step(1 / 60, 1, jump=tick == 0)
        self.assertLess(room.y, 102)

    def test_player_can_hold_the_spear_plate_before_sibling_arrives(self):
        room = LanternRoom(load_map(STAGES[2]))
        self.assertGreater(room.spear_height, 0)
        room.step(1 / 60, 0, interact=True)
        for _ in range(9):
            room.step(1 / 60, 1)
        for _ in range(8):
            room.step(1 / 60, 0)
        self.assertLess(room.sibling_x, 201)
        self.assertTrue(room.spear_plate_pressed)
        self.assertEqual(room.spear_height, 0)

    def test_spear_plate_releases_when_sibling_jumps_once(self):
        room = LanternRoom(load_map(STAGES[2]))
        dt = 1 / 60

        def let_sibling_reach_plate():
            room.step(dt, 0, interact=True)
            for _ in range(75):
                room.step(dt, 0)
            self.assertTrue(room.spear_plate_pressed)
            self.assertEqual(room.spear_height, 0)

        let_sibling_reach_plate()
        for _ in range(35):
            room.step(dt, 1)
            if room.sibling_hop is not None:
                break
        self.assertIsNotNone(room.sibling_hop)
        self.assertEqual(room.spear_height, 0)
        for _ in range(40):
            room.step(dt, 1)
            if room.death_elapsed is not None:
                break
        self.assertEqual(room.death_elapsed, 0)
        self.assertLess(room.sibling_y, 144)
        self.assertGreater(room.spear_height, 0)

        room.reset()
        let_sibling_reach_plate()
        for _ in range(32):
            room.step(dt, 1)
        self.assertGreater(room.x, 228)
        self.assertIsNone(room.death_elapsed)
        self.assertEqual(room.sibling_y, 144)

    def test_stage_two_punishes_rushing_and_waiting_under_the_low_lintel(self):
        room = LanternRoom(load_map(STAGES[2]))
        room.step(1 / 60, 0, interact=True)
        room.x = 230
        for _ in range(85):
            room.step(1 / 60, 1)
            if room.death_elapsed is not None:
                break
        self.assertEqual(room.death_elapsed, 0.0)

        room.reset()
        lamp, _ = room.lamps["Threshold lamp"]
        room.socket = room.data.object_named("Recess")
        room.x, room.y = lamp.x, lamp.y
        for _ in range(50):
            room.step(1 / 60, 0)
            if room.death_elapsed is not None:
                break
        self.assertEqual(room.death_elapsed, 0.0)

    def test_stage_two_brittle_ledge_breaks_and_resets(self):
        room = LanternRoom(load_map(STAGES[2]))
        ledge, = room.brittle_ledges
        room.socket = None
        room.x, room.y = ledge.x + 5, ledge.y
        room.step(1 / 60, 0)
        self.assertTrue(room.collision().supported(room.x, room.y, room.WIDTH))
        for _ in range(18):
            room.step(1 / 60, 0)
        self.assertFalse(room.collision().supported(room.x, ledge.y, room.WIDTH))
        room.reset()
        self.assertFalse(room.cracked_at)

    def test_stage_two_dock_removes_the_pier_from_the_orbs_light(self):
        room = LanternRoom(load_map(STAGES[2]))
        socket = room.data.object_named("Recess")
        room.x, room.y, room.socket = socket.x, socket.y, None
        self.assertTrue(room.illuminated(socket.x, 140))
        room.step(1 / 60, 0, interact=True)
        self.assertIs(room.socket, socket)
        self.assertFalse(room.illuminated(socket.x, 140))

    def test_stage_five_chute_lights_the_intermediate_ledge_before_descending(self):
        room = LanternRoom(load_map(STAGES[5]))
        room.x, room.y, room.socket = 364, 144, None
        self.assertFalse(room.illuminated(397, 186))
        room.step(1 / 60, 0, interact=True)
        for _ in range(60):
            room.step(1 / 60, 0)
        self.assertEqual(room.socket.name, "Catch basin")
        self.assertTrue(room.illuminated(397, 186))

    def test_stage_five_can_be_cleared_with_the_orb_in_hand(self):
        room = LanternRoom(load_map(STAGES[5]))
        self.replay(room, "e " + ROUTES[5].replace(" e ", " "))

    def test_boulder_starts_above_map_and_crushes_a_rushed_crossing(self):
        room = LanternRoom(load_map(STAGES[3]))
        trap, = room.drop_traps
        self.assertIsNone(room.trap_block(trap))
        room.socket = None
        room.x = 220
        airborne_above_map = False
        for _ in range(70):
            room.step(1 / 60, 1)
            block = room.trap_block(trap)
            airborne_above_map |= block is not None and block.y + block.height < 0
            if room.death_elapsed is not None:
                break
        self.assertTrue(airborne_above_map)
        self.assertEqual(room.death_elapsed, 0)
        self.assertEqual(room.death_impact, "boulder")

    def test_impacted_boulder_holds_then_crumble_debris_fades(self):
        room = LanternRoom(load_map(STAGES[3]))
        trap, = room.drop_traps
        view = LanternView(room, 800, 600)
        backend = Mock()
        room.drop_started[trap.name] = 0
        impact = room.DROP_WARNING + room.DROP_FALL
        room.elapsed = impact + room.DROP_HOLD / 2
        self.assertEqual(room.trap_block(trap).y + trap.height, trap.properties["floor"])

        def opacity(elapsed):
            room.elapsed = impact + room.DROP_HOLD + elapsed
            backend.image.reset_mock()
            view.draw(backend)
            return [call.kwargs["alpha"] for call in backend.image.call_args_list if "alpha" in call.kwargs]

        early = opacity(0.12)
        later = opacity(0.35)
        self.assertIsNone(room.trap_block(trap))
        self.assertEqual(len(early), 4)
        self.assertEqual(len(later), 4)
        self.assertGreater(max(early), max(later))
        self.assertEqual(opacity(0.56), [])

    def test_recovering_orb_releases_the_stage_eight_ram(self):
        room = LanternRoom(load_map(STAGES[8]))
        trap, = room.ram_traps
        room.socket = room.data.object_named("Drain foot")
        room.x, room.y = room.socket.x, room.socket.y
        room.step(1 / 60, 0)
        self.assertEqual(room.drop_started, {})
        room.step(1 / 60, 0, interact=True)
        self.assertIn(trap.name, room.drop_started)
        room.step(1 / 12, 0)
        backend = Mock()
        LanternView(room, 800, 600).draw(backend)
        self.assertEqual(room.ram_block(trap), trap)
        self.assertTrue(any(call.args[0].name == "dungeon_traps.png" and call.args[1] == (72, 0, 24, 16)
                            for call in backend.image.call_args_list))
        for _ in range(65):
            room.step(1 / 60, 0)
            if room.death_elapsed is not None:
                break
        self.assertEqual(room.death_elapsed, 0)
        self.assertEqual(room.death_impact, "ram")

    def test_stage_seven_projector_creates_the_lower_crossing(self):
        room = LanternRoom(load_map(STAGES[7]))
        room.x, room.y, room.socket = 365, 182, None
        self.assertFalse(room.collision().supported(439, 182, room.WIDTH))
        room.step(1 / 60, 0, interact=True)
        for _ in range(45):
            room.step(1 / 60, 0)
        self.assertTrue(room.collision().supported(439, 182, room.WIDTH))

    def test_stage_nine_requires_both_signals_and_clears_the_gate_at_the_high_lamp(self):
        room = LanternRoom(load_map(STAGES[9]))
        dt = 1 / 60
        self.assertIsNone(room.chain_started)
        gate = room.chain_gate
        self.assertTrue(room.collision().move(gate.x - 5, 144, room.WIDTH, room.HEIGHT, 9, 0)[2])
        room.x, room.socket = 340, None
        room.step(dt, 0)
        self.assertIsNotNone(room.chain_started)
        for _ in range(round(room.chain_high / dt) + 2):
            room.step(dt, 0)
        self.assertLess(room.chain_gate.y, gate.y)
        self.assertFalse(room.collision().move(gate.x - 5, 144, room.WIDTH, room.HEIGHT, 9, 0)[2])
        self.assertFalse(room.exit_ready)
        room.x = 460
        room.step(dt, 0)
        self.assertFalse(room.chain_returned)
        landing = room.chain_landing
        room.x, room.y = landing.x + 8, landing.y
        room.step(dt, 0)
        self.assertTrue(room.chain_latched)
        room.x, room.y = room.chain_reply.x, room.chain_reply.y
        room.step(dt, 0)
        self.assertFalse(room.chain_returned)
        self.assertIsNone(room.interaction())
        room.step(dt, 0, interact=True)
        self.assertTrue(room.carrying_lantern)
        counterweight, = room.drop_traps
        self.assertNotIn(counterweight.name, room.drop_started)

        lever = room.chain_lever
        room.x, room.y = lever.x, lever.y
        self.assertIs(room.interaction(), lever)
        room.step(dt, 0, interact=True)
        room.x, room.y = room.chain_reply.x, room.chain_reply.y
        self.assertLess(room.chain_reply_progress, 1)
        self.assertIsNone(room.interaction())
        for _ in range(45):
            room.step(dt, 0)
        self.assertIs(room.interaction(), room.chain_reply)
        self.assertNotIn(room.chain_beam, room.lights)
        self.assertNotIn(counterweight.name, room.drop_started)
        room.step(dt, 0, interact=True)
        self.assertTrue(room.chain_returned)
        self.assertIn(room.chain_beam, room.lights)
        self.assertIn(counterweight.name, room.drop_started)
        self.assertTrue(room.carrying_lantern)
        self.assertFalse(room.exit_ready)
        room.reset()
        self.assertIsNone(room.chain_started)
        self.assertEqual(room.chain_reply_progress, 0)
        self.assertFalse(room.chain_latched or room.chain_returned)

    def test_stage_nine_weak_stone_falls_if_the_player_waits_on_it(self):
        room = LanternRoom(load_map(STAGES[9]))
        weak, = room.brittle_ledges
        room.x, room.y, room.socket = weak.x + 6, weak.y, None
        room.step(1 / 60, 0)
        self.assertIn(weak, room.cracked_at)
        for _ in range(18):
            room.step(1 / 60, 0)
        self.assertGreater(room.y, weak.y)

    def test_stage_nine_signaling_and_waiting_in_the_recess_is_lethal(self):
        room = LanternRoom(load_map(STAGES[9]))
        room.x, room.y, room.socket = room.chain_reply.x, room.chain_reply.y, None
        room.chain_started, room.chain_latched = 0.0, True
        room.chain_reply_raised_at = -room.CHAIN_REPLY_RAISE_TIME
        room.step(1 / 60, 0, interact=True)
        for _ in range(45):
            room.step(1 / 60, 0)
            if room.death_elapsed is not None:
                break
        self.assertEqual(room.death_impact, "boulder")

    def test_stage_nine_rejoins_the_sibling_on_the_way_into_stage_ten(self):
        room = LanternRoom(load_map(STAGES[9]))
        view = LanternView(room, 800, 600)
        self.replay(room, "e " + ROUTES[9])
        self.assertEqual(room.sibling_y, room.y)
        self.assertEqual(room.sibling_x, room.sibling.properties["destination"])
        self.assertLess(room.sibling_x, room.exit.x)
        view.camera.focus(room.x, room.y)
        next_room = LanternRoom(load_map(STAGES[10]))
        incoming = walk_into_room(view, next_room)
        self.assertEqual(view.camera.screen_rect(room.x, room.y, 1, 1),
                         incoming.camera.screen_rect(next_room.x, next_room.y, 1, 1))
        self.assertTrue(next_room.carrying_lantern)
        self.replay(next_room, ROUTES[10])

    def test_stage_nine_can_return_to_the_lever_after_reaching_the_recess_first(self):
        room = LanternRoom(load_map(STAGES[9]))
        detour = "240 w28 218 e 235 j254 w35 j268 w35 261 j228 w35"
        route = ROUTES[9].replace("224 e", f"{detour} 224 e", 1)
        self.replay(room, "e " + route)
        self.assertTrue(room.chain_returned)

    def test_stage_ten_sibling_waits_for_the_light_to_reach_them(self):
        room = LanternRoom(load_map(STAGES[10]))
        socket = room.exit_socket
        room.x, room.y, room.socket = socket.x, socket.y, None
        room.step(1 / 60, 0, interact=True)
        for _ in range(20):
            room.step(1 / 60, 0)
        self.assertEqual(room.sibling_x, room.sibling.x)
        self.assertFalse(room.exit_ready)
        for _ in range(55):
            room.step(1 / 60, 0)
        self.assertGreater(room.sibling_x, room.sibling.x)

    def test_stage_ten_walks_from_the_lift_to_the_surface_in_the_same_room(self):
        room = LanternRoom(load_map(STAGES[10]))
        surface, = (part for part in room.data.sprites if part.image.name == "service_exit.png")
        self.assertLess(room.escape_winch.properties["liftX"], surface.x)
        self.assertLess(surface.x + surface.width / 2, room.exit.x)
        self.replay(room, "e " + ROUTES[10])
        self.assertEqual(room.y, room.exit.y + room.exit.height)
        self.assertIs(room.socket, room.exit_socket)
        self.assertGreater(room.sibling_y, room.y)
        view = LanternView(room, 800, 600)
        view.camera.focus(room.x, room.y)
        backend = Mock()
        view.draw(backend)
        images = {call.args[0].name for call in backend.image.call_args_list}
        self.assertIn("service_exit.png", images)
        self.assertNotIn("opening_surface.png", images)

    def test_stage_ten_lift_and_shaft_share_the_camera_from_departure_to_arrival(self):
        room = LanternRoom(load_map(STAGES[10]))
        lift_x = room.escape_winch.properties["liftX"]
        room.x, room.y, room.escape_elapsed = lift_x, room.escape_winch.y, 0.0
        view = LanternView(room, 800, 600)
        self.assertGreater(room.y - (room.exit.y + room.exit.height), view.camera.view[3])
        backend = Mock()
        shaft, = (part for part in room.data.sprites if part.image.name == "opening_shaft.png")

        def check_shot():
            backend.image.reset_mock()
            view.draw(backend)
            backdrop, = [call.args for call in backend.image.call_args_list
                         if call.args[0].name == "opening_shaft.png"]
            self.assertEqual(backdrop[1], shaft.source)
            self.assertEqual(backdrop[2], view.camera.screen_rect(shaft.x, shaft.y, shaft.width, shaft.height))
            cabin, = [call.args for call in backend.image.call_args_list
                      if call.args[0].name == "escape_winch.png" and call.args[1][0] == 22]
            self.assertEqual(cabin[2], view.camera.screen_rect(lift_x - 12, room.y - 26, 24, 29))
            return backdrop[2][1]

        starting_y = check_shot()
        for _ in range(120):
            room.step(1 / 60, 1)
            view.follow_player(1, 1 / 60)
        middle_y = check_shot()
        self.assertEqual(room.x, lift_x)
        while room.escape_elapsed < room.ESCAPE_RIDE_TIME:
            room.step(1 / 60, 1)
            view.follow_player(1, 1 / 60)
        self.assertEqual(room.y, room.exit.y + room.exit.height)
        self.assertGreater(starting_y, middle_y)
        self.assertGreater(middle_y, check_shot())

    def test_stage_ten_ending_walks_out_of_frame_even_with_left_held(self):
        room = LanternRoom(load_map(STAGES[10]))
        self.replay(room, "e " + ROUTES[10])
        samples = []
        backend, stepper = Mock(), Mock()
        stepper.advance.side_effect = lambda _, step: step(1 / 60)
        backend.poll_events.side_effect = lambda: [InputEvent("key_down", "a")] if len(samples) == 1 else []

        def capture():
            samples.append((room.x, room.walk_time, [call.args[1][3] for call in backend.overlay.call_args_list
                                                    if call.args[0] == (0, 0, 800, 600)]))
            backend.overlay.reset_mock()

        backend.present.side_effect = capture
        with patch.object(app, "Pico2DBackend", return_value=backend), patch.object(app, "sleep"), \
                patch.object(app, "FixedStepper", return_value=stepper), patch.object(app, "LanternView"):
            app.run(room, 150, None)

        self.assertGreater(samples[10][0], samples[0][0])
        self.assertGreater(samples[10][1], 0)
        first_fade = next(x for x, _, overlays in samples if any(overlays))
        self.assertGreaterEqual(first_fade - 10, room.data.width)
        self.assertEqual(samples[-1][2], [255])

    def test_stage_eight_dock_darkens_the_grille_and_recovery_opens_it(self):
        room = LanternRoom(load_map(STAGES[8]))
        socket = room.data.object_named("Drain foot")
        room.x, room.y, room.socket = 447, 198, None
        self.assertTrue(room.collision().move(447, 198, room.WIDTH, room.HEIGHT, 19, 0)[2])
        room.socket = socket
        self.assertFalse(room.collision().move(447, 198, room.WIDTH, room.HEIGHT, 19, 0)[2])

        room.x = socket.x
        room.step(1 / 60, 0, interact=True)
        ram, = room.ram_traps
        self.assertFalse(room.grille_open(ram.name))
        room.elapsed += 1
        room.x = 447
        self.assertTrue(room.grille_open(ram.name))
        self.assertFalse(room.collision().move(447, 198, room.WIDTH, room.HEIGHT, 19, 0)[2])

    def test_spears_first_ambush_a_walking_player_and_then_cycle_after_respawn(self):
        room = LanternRoom(load_map(STAGES[6]))
        trap = room.timed_spears[0]
        room.socket = None
        room.x, room.y = trap.x - 5, trap.y + trap.height
        for _ in range(40):
            room.step(1 / 60, 0)
        self.assertEqual(room.timed_spear_height(trap), 0)
        self.assertIsNone(room.death_elapsed)
        for _ in range(4):
            room.step(1 / 60, 1)
            if room.death_elapsed is not None:
                break
        self.assertEqual(room.death_elapsed, 0)
        self.assertEqual(room.death_impact, "spears")
        self.assertEqual(room.timed_spear_height(trap), trap.height)

        for _ in range(65):
            room.step(1 / 60, 0)
        self.assertIsNone(room.death_elapsed)
        heights = set()
        for _ in range(108):
            room.step(1 / 60, 0)
            heights.add(room.timed_spear_height(trap))
        self.assertIn(0, heights)
        self.assertIn(trap.height, heights)
        self.assertIsNone(room.spear_phase(room.timed_spears[1]))

    def test_fixed_lamp_animates_without_an_interaction_and_stays_on_after_reset(self):
        room = LanternRoom(load_map(STAGES[6]))
        lamp, radius = room.lamps["Sunken wick"]
        room.x, room.y, room.socket = lamp.x, lamp.y, None
        view = LanternView(room, 800, 600)
        backend = Mock()

        def effects():
            backend.image.reset_mock()
            view.draw(backend)
            return [(call.args[1], call.args[2]) for call in backend.image.call_args_list
                    if call.args[0].name == "beacon_fire.png"]

        self.assertIsNone(room.interaction())
        first = effects()
        self.assertEqual(len(first), 8)
        room.step(1 / 60, 0, interact=True)
        for _ in range(12):
            room.step(1 / 60, 0)
        second = effects()
        self.assertNotEqual(first[0][0], second[0][0])
        self.assertNotEqual([ember[1] for ember in first[1:]], [ember[1] for ember in second[1:]])
        self.assertIn((lamp.x, lamp.y - 8, radius), room.lights)
        room.reset()
        self.assertIn((lamp.x, lamp.y - 8, radius), room.lights)

    def test_exit_only_hints_at_the_remaining_non_lamp_requirements(self):
        room = LanternRoom(load_map(STAGES[6]))
        room.socket = None
        view = LanternView(room, 800, 600)
        backend = Mock()
        view.draw(backend)
        backend.text.assert_not_called()

        room.x, room.y = room.exit.x - 3, room.exit.y + room.exit.height
        view.camera.focus(room.x, room.y)
        view.draw(backend)
        self.assertEqual(backend.text.call_args_list[0].args[2], "아직 찾지 못한 열쇠가 1개 남았다.")

        backend.text.reset_mock()
        room.collected.update(range(len(room.keys)))
        view.draw(backend)
        backend.text.assert_not_called()

    def replay(self, room, route):
        if room.exit.properties.get("carry"):
            route += f" {room.exit.x - room.start.x + 1:g}"
        for command in route.split():
            if room.complete:
                return
            if command == "e":
                room.step(1 / 60, 0, interact=True)
            elif command.startswith("w"):
                for _ in range(int(command[1:])):
                    room.step(1 / 60, 0)
            else:
                jump = command.startswith("j")
                x = room.start.x + int(command.lstrip("j"))
                direction = 1 if x > room.x else -1
                for tick in range(230):
                    if room.complete or (abs(room.x - x) <= 0.9 and (tick or not jump)):
                        break
                    room.step(1 / 60, direction, jump=jump and tick == 0)
                    self.assertIsNone(room.death_elapsed, command)
                else:
                    self.fail(f"{command}: stopped at {room.x - room.start.x:.1f}, {room.y:.1f}")
            self.assertIsNone(room.death_elapsed, command)
        self.assertTrue(room.complete)

    def test_story_is_solvable_using_game_inputs_at_all_ten_stage_entries(self):
        for stage, route in ROUTES.items():
            with self.subTest(stage=stage):
                room = LanternRoom(load_map(STAGES[stage]))
                self.assertFalse(room.beacons)
                self.replay(room, "e " + route)
                if stage == 4:
                    self.assertEqual(room.sibling_y, room.sibling.properties["fallY"])
                if stage == 10:
                    self.assertEqual(room.sibling_x, room.sibling.properties["destination"])
                    self.assertGreater(room.sibling_y, room.y)
                    self.assertEqual(room.escape_elapsed, room.ESCAPE_RIDE_TIME)
                    self.assertIs(room.socket, room.exit_socket)

    def test_all_ten_rooms_can_be_completed_in_one_run(self):
        room = LanternRoom(load_map(STAGES[1]))
        for stage, route in ROUTES.items():
            with self.subTest(stage=stage):
                self.replay(room, ("e " if stage == 1 else "") + route)
                if stage < 10:
                    upcoming = LanternRoom(load_map(STAGES[stage + 1]))
                    room = walk_into_room(LanternView(room, 800, 600), upcoming).room

    def test_late_rooms_have_mandatory_interaction_even_if_the_player_enters_with_the_orb(self):
        for stage in range(6, 11):
            with self.subTest(stage=stage):
                room = LanternRoom(load_map(STAGES[stage]))
                room.socket = None
                room.x, room.y = room.exit.x - 5, room.exit.y + room.exit.height
                for tick in range(120):
                    room.step(1 / 60, 1, jump=tick % 31 == 0)
                self.assertFalse(room.complete)

    def test_ten_rooms_share_the_lit_threshold(self):
        self.assertEqual(tuple(STAGES), tuple(range(1, 11)))
        rooms = [LanternRoom(load_map(path)) for path in STAGES.values()]
        for old, new in zip(rooms, rooms[1:]):
            with self.subTest(room=old.data.path.parent.name):
                old_view = LanternView(old, 800, 600)
                old.x, old.y = old.exit.x + 0.5, old.exit.y + old.exit.height
                old_view.camera.focus(old.x, old.y)
                old.walk_time = 0.25
                old.socket = None
                incoming = walk_into_room(old_view, new)
                self.assertEqual(incoming.camera.screen_rect(new.x, new.y, 1, 1),
                                 old_view.camera.screen_rect(old.x, old.y, 1, 1))
                self.assertEqual(new.walk_time, old.walk_time)
                self.assertTrue(new.carrying_lantern)
                self.assertTrue(new.collision().supported(new.x, new.y, new.WIDTH))

    def test_shared_floor_texture_lines_up_on_each_side_of_a_stage_swap(self):
        def texture_at(view, x):
            backend = Mock()
            view.draw(backend)
            screen_x, y, _, _ = view.camera.screen_rect(x, view.room.start.y, 1, 12)
            return next(source[0] + (screen_x - destination[0]) // view.camera.scale
                        for path, source, destination, *_ in
                        (call.args for call in backend.image.call_args_list)
                        if path.name == "stone.png" and destination[1] == y
                        and destination[0] <= screen_x < destination[0] + destination[2])

        for stage in range(1, 10):
            with self.subTest(stage=stage):
                old = LanternRoom(load_map(STAGES[stage]))
                new = LanternRoom(load_map(STAGES[stage + 1]))
                old.x, old.y = old.exit.x, 144
                old_view = LanternView(old, 800, 600)
                incoming = walk_into_room(old_view, new)
                self.assertEqual(texture_at(old_view, old.exit.x + 11),
                                 texture_at(incoming, new.start.x + 11))

    def test_themed_floor_and_backdrop_use_partial_opacity_near_the_corridor(self):
        for stage, theme in ((5, "shaft"), (7, "stairs"), (8, "sump")):
            with self.subTest(stage=stage):
                backend = Mock()
                room = LanternRoom(load_map(STAGES[stage]))
                view = LanternView(room, 800, 600)
                view.draw(backend)
                edge, *_ = view.camera.screen_rect(room.start.x + 48, 0, 1, 1)
                for suffix in ("floor", "backdrop"):
                    calls = [call for call in backend.image.call_args_list
                             if call.args[0].name == f"{theme}_{suffix}.png"]
                    self.assertTrue(any(call.kwargs.get("alpha", 255) < 255 for call in calls))
                    self.assertTrue(any(call.kwargs.get("alpha", 255) == 255 for call in calls))
                    self.assertTrue(all(call.args[2][0] >= edge for call in calls))

    def test_linked_entry_reveals_the_sibling_and_spear_before_player_reaches_them(self):
        previous = LanternRoom(load_map(STAGES[1]))
        previous.x, previous.y, previous.socket = previous.exit.x + 0.5, 144, None
        room = LanternRoom(load_map(STAGES[2]))
        view = walk_into_room(LanternView(previous, 800, 600), room)
        backend = Mock()

        def entry_sprites():
            backend.image.reset_mock()
            view.draw(backend)
            return [call.kwargs.get("alpha", 255) for call in backend.image.call_args_list
                    if call.args[0].name in ("sibling.png", "rust_spears.png", "pressure_treadle.png")]

        self.assertEqual(entry_sprites(), [])
        room.x += 6
        partly_revealed = entry_sprites()
        self.assertTrue(partly_revealed)
        self.assertTrue(all(0 < alpha < 255 for alpha in partly_revealed))
        room.x += 6
        revealed = entry_sprites()
        self.assertTrue(revealed)
        self.assertEqual(set(revealed), {255})
        room.x -= 12
        self.assertEqual(entry_sprites(), revealed)

    def test_linked_entry_keeps_the_orb_mask_as_distant_lights_appear(self):
        previous = LanternRoom(load_map(STAGES[3]))
        previous.x, previous.y, previous.socket = previous.exit.x + 0.5, 144, None
        room = LanternRoom(load_map(STAGES[4]))
        view = walk_into_room(LanternView(previous, 800, 600), room)
        view.camera.set_position(135, 0)
        backend = Mock()
        room.x += 6
        view.draw(backend)
        self.assertTrue(any(call.args[0].name == "lantern_darkness.png"
                            for call in backend.image.call_args_list))

    def test_jump_over_a_threshold_preserves_motion(self):
        old = LanternRoom(load_map(STAGES[1]))
        new = LanternRoom(load_map(STAGES[2]))
        old.x = old.exit.x - 4
        old.socket = None
        view = LanternView(old, 800, 600)
        for tick in range(12):
            old.step(1 / 60, 1, jump=tick == 0)
            if old.complete:
                break
        self.assertTrue(old.complete)
        self.assertFalse(old.grounded)
        walk_into_room(view, new)
        self.assertEqual(new.y, old.y)
        self.assertEqual(new.vy, old.vy)
        self.assertEqual(new.grounded, old.grounded)
