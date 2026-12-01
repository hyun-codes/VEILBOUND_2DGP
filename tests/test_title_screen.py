import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from game import app
from game.lantern_room import LanternRoom
from game.lantern_view import LanternView
from game.map_loader import load_map
from game.opening import OPENING_LEAD_IN
from game.pico2d_backend import InputEvent
from game.stage_select import RELEASE_TIME, StageSelect, card_at, load_clears, save_clears
from game.title_screen import TitleScreen


class TitleScreenTest(unittest.TestCase):
    def test_keyboard_opens_settings_toggles_motion_and_returns(self):
        title = TitleScreen()
        title.handle(InputEvent("key_down", "s"))
        self.assertIsNone(title.handle(InputEvent("key_down", "enter")))
        self.assertTrue(title.in_settings)
        title.handle(InputEvent("key_down", "space"))
        self.assertFalse(title.motion)
        title.handle(InputEvent("key_down", "escape"))
        self.assertFalse(title.in_settings)
        title.handle(InputEvent("key_down", "up"))
        self.assertEqual(title.handle(InputEvent("key_down", "enter")), "play")

    def test_mouse_hover_does_not_activate_and_click_only_accepts_menu_rows(self):
        title = TitleScreen()
        self.assertIsNone(title.handle(InputEvent("hover", x=400, y=195)))
        self.assertEqual(title.selected, 2)
        self.assertIsNone(title.handle(InputEvent("click", x=400, y=60)))
        self.assertEqual(title.handle(InputEvent("click", x=400, y=195)), "quit")

    def test_start_opens_stage_select_and_then_loads_the_selected_room(self):
        backend = Mock()
        enter = InputEvent("key_down", "enter")
        backend.poll_events.side_effect = [[], [enter], [enter]]
        with patch.object(app, "Pico2DBackend", return_value=backend), patch.object(app, "sleep"), \
                patch.object(app, "load_clears", return_value=3), \
                patch.object(app, "load_map", wraps=app.load_map) as load, \
                patch.object(app, "LanternView") as view:
            app.run(None, 3, None)
        load.assert_called_once_with(app.STAGES[4])
        self.assertEqual(view.call_args.args[0].data.path, app.STAGES[4])
        backend.text.assert_any_call(unittest.mock.ANY, 74, "VEILBOUND", 400, 438, unittest.mock.ANY)
        backend.text.assert_any_call(unittest.mock.ANY, 14, "SELECT STAGE", 400, 489, unittest.mock.ANY)
        backend.close.assert_called_once()

    def test_stage_select_locks_future_cards_then_releases_chain_and_drops_lock(self):
        select = StageSelect(1, newly_opened=2)
        backend = Mock()

        def click(stage):
            x, y = card_at(stage)
            return select.handle(InputEvent("click", x=x + 50, y=y + 63))

        def hardware(dt):
            backend.image.reset_mock()
            select.draw(backend, dt)
            x, y = card_at(2)
            return [(src, dst) for path, src, dst in
                    (call.args for call in backend.image.call_args_list)
                    if path.name == "stage_lock.png"
                    and x < dst[0] < x + 136 and y < dst[1] < y + 136]

        self.assertEqual(click(1), 1)
        self.assertIsNone(click(3))
        self.assertIsNone(click(2))
        hanging = hardware(0)
        slipping = hardware(0.57)
        self.assertEqual(len(hanging), 4)
        self.assertNotEqual(slipping[0][1], hanging[0][1])
        self.assertLess(slipping[-1][1][1], hanging[-1][1][1])
        self.assertEqual(hardware(RELEASE_TIME), [])
        self.assertEqual(click(2), 2)
        self.assertIsNone(click(3))

    def test_clear_marks_reopen_progress_without_a_replay_lowering_it(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cleared"
            self.assertEqual(load_clears(path), 0)
            save_clears(path, 3)
            save_clears(path, 1)
            self.assertEqual(StageSelect(load_clears(path)).playable(), 4)
            save_clears(path, 10)
            self.assertEqual(StageSelect(load_clears(path)).playable(), 10)

    def test_campaign_clear_returns_to_selection_and_persists_before_release(self):
        backend = Mock()
        enter = InputEvent("key_down", "enter")
        backend.poll_events.side_effect = [[enter], [enter], [], [enter]]
        room = Mock(complete=True, walk_through=True)
        room.data.properties = {"stage": 2}
        stepper = Mock()
        stepper.advance.side_effect = lambda _, step: step(1 / 60)
        with TemporaryDirectory() as directory:
            save = Path(directory) / "cleared"
            save_clears(save, 1)
            with patch.object(app, "SAVE_PATH", save), patch.object(app, "sleep"), \
                    patch.object(app, "Pico2DBackend", return_value=backend), \
                    patch.object(app, "FixedStepper", return_value=stepper), \
                    patch.object(app, "LanternRoom", return_value=room) as load, \
                    patch.object(app, "LanternView"):
                app.run(None, 4, None)
            self.assertEqual(load_clears(save), 2)
            load.assert_called_once()
        backend.text.assert_any_call(unittest.mock.ANY, 10, "UNSEALING", 400, 323,
                                     unittest.mock.ANY)

    def test_stage_argument_bypasses_title(self):
        with patch.object(app, "run") as run:
            self.assertEqual(app.main(["--stage", "6", "--frames", "1"]), 0)
        self.assertEqual(run.call_args.args[0].data.path, app.STAGES[6])

    def test_opening_shows_surface_then_falling_wall_and_dust_before_waking(self):
        room = LanternRoom(load_map(app.STAGES[1]))
        view = LanternView(room, 800, 600)
        backend = Mock()

        def artwork(elapsed):
            backend.image.reset_mock()
            view.intro = elapsed
            view.draw(backend)
            return [call.args for call in backend.image.call_args_list]

        surface = artwork(0.60 - OPENING_LEAD_IN)
        collapse = artwork(1.72 - OPENING_LEAD_IN)
        self.assertTrue(any(args[0].name == "opening_surface.png" for args in surface))
        for name in ("raincoat_child.png", "sibling.png"):
            feet_before = next(args[2][1] for args in surface if args[0].name == name)
            feet_after = next(args[2][1] for args in collapse if args[0].name == name)
            self.assertGreater(feet_before, 400)
            self.assertLess(feet_after, feet_before)
        self.assertFalse(any(args[0].name == "opening_gap.png" for args in surface))
        self.assertTrue(any(args[0].name == "opening_gap.png" for args in collapse))
        pieces = [args for args in collapse if args[0].name == "opening_surface.png"]
        self.assertGreaterEqual(len(pieces), 5)
        self.assertTrue(any(args[2][1] < 340 for args in pieces[1:]))
        falling = [args[2] for args in artwork(0.48) if args[0].name == "opening_wall.png"]
        landed = [args[2] for args in artwork(0.70) if args[0].name == "opening_wall.png"]
        self.assertEqual(len(falling), 1)
        self.assertEqual(len(landed), 1)
        self.assertLess(landed[0][1], falling[0][1])
        self.assertTrue(any(args[0].name == "opening_dust.png" for args in artwork(0.70)))

    def test_bridge_sags_from_center_out_and_children_lose_footing_separately(self):
        room = LanternRoom(load_map(app.STAGES[1]))
        view = LanternView(room, 800, 600)
        backend = Mock()

        def artwork(elapsed):
            backend.image.reset_mock()
            view.intro = elapsed - OPENING_LEAD_IN
            view.draw(backend)
            return backend.image.call_args_list

        warning = artwork(0.88)
        self.assertTrue(any(call.args[0].name == "opening_dust.png" for call in warning))
        first_drop = artwork(1.25)
        next_drop = artwork(1.44)
        gaps = lambda calls: sum(call.args[0].name == "opening_gap.png" for call in calls)
        self.assertLess(gaps(warning), gaps(first_drop))
        self.assertLess(gaps(first_drop), gaps(next_drop))
        coats = lambda calls: next(call.args for call in calls if call.args[0].name == "raincoat_child.png")
        siblings = lambda calls: next(call.args for call in calls if call.args[0].name == "sibling.png")
        self.assertEqual(coats(first_drop)[1][0], 126)
        self.assertEqual(siblings(first_drop)[4], 0)
        self.assertNotEqual(siblings(next_drop)[4], 0)

    def test_camera_follows_the_fall_before_the_shaft_takes_over(self):
        view = LanternView(LanternRoom(load_map(app.STAGES[1])), 800, 600)
        backend = Mock()

        def backgrounds(elapsed):
            backend.image.reset_mock()
            view.intro = elapsed - OPENING_LEAD_IN
            view.draw(backend)
            return {call.args[0].name: call for call in backend.image.call_args_list
                    if call.args[1][2:] == (266, 200)}

        surface = backgrounds(1.68)["opening_surface.png"]
        self.assertGreater(surface.args[2][1], 0)
        overlap = backgrounds(1.86)
        self.assertIn("opening_surface.png", overlap)
        self.assertTrue(0 < overlap["opening_shaft.png"].kwargs["alpha"] < 255)

    def test_wake_animation_plays_the_in_between_poses_and_settles_on_gameplay_idle(self):
        room = LanternRoom(load_map(app.STAGES[1]))
        view = LanternView(room, 800, 600)
        backend = Mock()

        def character_draw():
            backend.image.reset_mock()
            view.draw(backend)
            return next(call.args[:3] for call in backend.image.call_args_list
                        if call.args[0].name in ("wake.png", "raincoat_child.png"))

        sequence = []
        for tick in range(145):
            view.intro = tick / 60
            pose = character_draw()
            if not sequence or sequence[-1][:2] != pose[:2]:
                sequence.append(pose)
        view.intro = None
        self.assertEqual(len(sequence), 13)
        self.assertEqual(len(set(pose[1] for pose in sequence[:-1])), 12)
        self.assertEqual(sequence[-1], character_draw())

    def test_shaft_background_moves_faster_as_both_children_keep_falling(self):
        room = LanternRoom(load_map(app.STAGES[1]))
        view = LanternView(room, 800, 600)
        backend = Mock()
        offsets = []
        for elapsed in (-1.0, -0.7, -0.4):
            view.intro = elapsed
            backend.image.reset_mock()
            view.draw(backend)
            calls = [call.args for call in backend.image.call_args_list]
            shafts = [source[1] for path, source, *_ in calls if path.name == "opening_shaft.png"]
            self.assertEqual(len(shafts), 1)
            offsets.append(shafts[0])
            self.assertTrue(any(path.name == "raincoat_child.png" and source[0] == 126
                                for path, source, *_ in calls))
            self.assertTrue(any(path.name == "sibling.png" for path, *_ in calls))

        self.assertGreater(offsets[1], offsets[0])
        self.assertGreater(offsets[2] - offsets[1], offsets[1] - offsets[0])
