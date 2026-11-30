import unittest
from unittest.mock import Mock, patch

from game import app
from game.lantern_room import LanternRoom
from game.lantern_view import LanternView
from game.map_loader import load_map
from game.opening import OPENING_LEAD_IN
from game.pico2d_backend import InputEvent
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

    def test_default_run_loads_first_room_only_after_play(self):
        backend = Mock()
        backend.poll_events.side_effect = [[], [InputEvent("key_down", "enter")]]
        with patch.object(app, "Pico2DBackend", return_value=backend), patch.object(app, "sleep"), \
                patch.object(app, "load_map", wraps=app.load_map) as load, \
                patch.object(app, "LanternView") as view:
            app.run(None, 2, None)
        load.assert_called_once_with(app.STAGES[1])
        self.assertEqual(view.call_args.args[0].data.path, app.STAGES[1])
        backend.text.assert_any_call(unittest.mock.ANY, 74, "VEILBOUND", 400, 438, unittest.mock.ANY)
        backend.close.assert_called_once()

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
        collapse = artwork(1.55 - OPENING_LEAD_IN)
        self.assertTrue(any(args[0].name == "opening_surface.png" for args in surface))
        for name in ("raincoat_child.png", "sibling.png"):
            feet_before = next(args[2][1] for args in surface if args[0].name == name)
            feet_after = next(args[2][1] for args in collapse if args[0].name == name)
            self.assertGreater(feet_before, 400)
            self.assertLess(feet_after, feet_before)
        self.assertFalse(any(args[0].name == "opening_gap.png" for args in surface))
        self.assertTrue(any(args[0].name == "opening_gap.png" for args in collapse))
        pieces = [args for args in collapse if args[0].name == "opening_surface.png"]
        self.assertEqual(len(pieces), 3)
        self.assertTrue(all(args[2][1] < 350 for args in pieces[1:]))
        falling = [args[2] for args in artwork(0.48) if args[0].name == "opening_wall.png"]
        landed = [args[2] for args in artwork(0.70) if args[0].name == "opening_wall.png"]
        self.assertEqual(len(falling), 1)
        self.assertEqual(len(landed), 1)
        self.assertLess(landed[0][1], falling[0][1])
        self.assertTrue(any(args[0].name == "opening_dust.png" for args in artwork(0.70)))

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
