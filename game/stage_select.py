"""Campaign selection, saved clears, and the chain release."""

from math import pi
from pathlib import Path

from game.title_screen import BACKGROUND, FONT, ASSETS


STAGE_NAMES = ("THE WAKING ROOM", "THE LOW DOOR", "EMPTY LOFT", "BROKEN STAIRS",
               "THE DROP SHAFT", "OUTER GATE", "TWIN STAIRS", "SUNKEN WELL",
               "FOLDED PASSAGE", "LAST THRESHOLD")
ART_SIZE = (120, 84)
PREVIEWS = ASSETS / "ui/stage_previews.png"
HARDWARE = ASSETS / "ui/stage_lock.png"
SAVE_PATH = Path.home() / ".veilbound" / "cleared"
RELEASE_TIME = 1.12


def load_clears(path):
    return next((stage for stage in range(len(STAGE_NAMES), 0, -1)
                 if (path / str(stage)).is_file()), 0)


def save_clears(path, clears):
    path.mkdir(parents=True, exist_ok=True)
    (path / str(clears)).touch()


def card_at(stage):
    row, column = divmod(stage - 1, 5)
    return 52 + 140 * column, 310 - 156 * row


class StageSelect:
    def __init__(self, clears, selected=None, newly_opened=None):
        self.clears = clears
        self.available = min(clears + 1, len(STAGE_NAMES))
        self.selected = selected or self.available
        self.newly_opened = newly_opened
        self.release = 0.0
        self.save_error = False

    def handle(self, event):
        if event.kind in ("hover", "click"):
            if 35 <= event.x <= 140 and 35 <= event.y <= 86:
                return "back" if event.kind == "click" else None
            for stage in range(1, len(STAGE_NAMES) + 1):
                x, y = card_at(stage)
                if x <= event.x < x + 136 and y <= event.y < y + 136:
                    self.selected = stage
                    if event.kind == "click":
                        return self.playable()
                    break
        elif event.kind == "key_down":
            if event.key == "escape":
                return "back"
            if event.key in ("enter", "space"):
                return self.playable()
            if event.key in ("left", "a", "right", "d", "up", "w", "down", "s"):
                row, column = divmod(self.selected - 1, 5)
                column = (column + int(event.key in ("right", "d"))
                          - int(event.key in ("left", "a"))) % 5
                row = (row + int(event.key in ("down", "s"))
                       - int(event.key in ("up", "w"))) % 2
                self.selected = row * 5 + column + 1
        return None

    def playable(self):
        if self.selected <= self.available and self.selected != self.newly_opened:
            return self.selected
        return None

    def draw(self, backend, dt):
        if self.newly_opened:
            self.release += dt
            if self.release >= RELEASE_TIME:
                self.newly_opened = None
        backend.begin((8, 9, 16))
        backend.image(BACKGROUND, (0, 0, 400, 300), (0, 0, 800, 600))
        backend.overlay((0, 0, 800, 600), (6, 10, 15, 155))
        backend.text(FONT, 38, "DESCENT", 400, 536, (231, 222, 198))
        backend.text(FONT, 14, "SELECT STAGE", 400, 489, (169, 166, 153))
        for stage, name in enumerate(STAGE_NAMES, 1):
            x, y = card_at(stage)
            selected = self.selected == stage
            locked = stage > self.available
            opening = stage == self.newly_opened
            ready_color = (228, 208, 153)
            outline = (158, 130, 76, 255) if selected else (66, 71, 72, 255)
            backend.overlay((x, y, 136, 136), outline)
            backend.overlay((x + 2, y + 2, 132, 132), (13, 19, 24, 255))
            col, row = (stage - 1) % 5, (stage - 1) // 5
            width, height = ART_SIZE
            preview = (x + 8, y + 45, width, height)
            backend.image(PREVIEWS, (col * width, row * height, width, height), preview)
            if locked or opening:
                shade = 154 if locked else round(154 * (1 - self.release / RELEASE_TIME))
                backend.overlay(preview, (5, 8, 13, shade))
                self.draw_lock(backend, x, y, self.release if opening else 0)
            color = ready_color if selected else (176, 181, 181)
            backend.text(FONT, 11, f"{stage:02d}  {name}", x + 68, y + 28, color)
            status = ("CLEARED" if stage <= self.clears else "LOCKED" if locked
                      else "UNSEALING" if opening else "READY")
            backend.text(FONT, 10, status, x + 68, y + 13, (148, 150, 142))
        backend.text(FONT, 16, "ESC  BACK", 87, 60, (212, 207, 191))
        hint = "CLEAR SAVED FOR THIS SESSION" if self.save_error else "ARROWS  SELECT     ENTER  PLAY"
        backend.text(FONT, 13, hint, 627, 60, (169, 166, 153))

    @staticmethod
    def draw_lock(backend, x, y, elapsed):
        release = min(1, elapsed / 0.64)
        fall = max(0.0, elapsed - 0.30)
        if release < 1:
            slip = round(19 * release)
            sag = round(30 * release * release)
            tilt = release * pi / 3
            backend.image(HARDWARE, (0, 0, 40, 12), (x + 27 - slip, y + 83 - sag, 42, 12),
                          angle=0.25 - tilt)
            backend.image(HARDWARE, (40, 0, 40, 12), (x + 67 + slip, y + 83 - sag, 42, 12),
                          angle=0.25 + tilt)
            backend.image(HARDWARE, (0, 0, 80, 12), (x + 28, y + 83 - sag, 80, 12),
                          angle=-0.31 + tilt * 0.65)
        bottom = y + 63 - round(320 * fall * fall)
        if bottom >= y + 4:
            backend.image(HARDWARE, (80, 0, 24, 30), (x + 50, bottom, 36, 45),
                          angle=fall * 1.8)
