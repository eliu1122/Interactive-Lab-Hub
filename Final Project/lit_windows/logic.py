"""The rules, kept apart from the hardware so they can be tested on a laptop.

AI Disclaimer: written with help from AI (Claude Code).
"""
import io
import math

from PIL import Image

SCREEN = (240, 135)         # MiniPiTFT, landscape
ARRIVE_SECONDS = 1.0        # seen this long without a break = sitting down
LEAVE_SECONDS = 3.0         # not seen for this long = gone
PHOTO_SECONDS = 10.0        # how long a photo stays on the big screen
PULSE_SECONDS = 3.0         # one full breath of the OLED


class Presence:
    """Turns flickery "is someone close?" answers into a steady near / not near."""

    def __init__(self):
        self.near = False
        self._seen_since = None
        self._last_seen = None
        self.sitting_since = None

    def update(self, seen, now):
        if seen:
            if self._seen_since is None:
                self._seen_since = now
            self._last_seen = now
            if not self.near and now - self._seen_since >= ARRIVE_SECONDS:
                self.sitting_since = now
                self.near = True
        else:
            self._seen_since = None
            if self.near and now - self._last_seen >= LEAVE_SECONDS:
                self.near = False
                self.sitting_since = None
        return self.near


class BigScreen:
    """Decides what the MiniPiTFT shows: "off", "window" or "photo".

    It is only on while I am sitting. A photo that arrives while I am away waits for me.
    """

    def __init__(self):
        self.photo = None
        self._shown_at = None

    def receive(self, image):
        self.photo, self._shown_at = image, None

    def update(self, near, now):
        if self._shown_at is not None and now - self._shown_at >= PHOTO_SECONDS:
            self.photo = self._shown_at = None
        if not near:
            return "off"
        if self.photo is not None:
            if self._shown_at is None:
                self._shown_at = now
            return "photo"
        return "window"


def pulse_level(elapsed):
    """OLED contrast, 0 to 255 and back, once every PULSE_SECONDS."""
    return int(255 * (1 - math.cos(2 * math.pi * elapsed / PULSE_SECONDS)) / 2)


def fit(image):
    """Crop to the screen's shape from the middle, then shrink to fit it."""
    image = image.convert("RGB")
    w, h = image.size
    scale = max(SCREEN[0] / w, SCREEN[1] / h)
    image = image.resize((max(SCREEN[0], round(w * scale)), max(SCREEN[1], round(h * scale))))
    left, top = (image.width - SCREEN[0]) // 2, (image.height - SCREEN[1]) // 2
    return image.crop((left, top, left + SCREEN[0], top + SCREEN[1]))


def to_jpeg(image):
    out = io.BytesIO()
    fit(image).save(out, "JPEG", quality=85)
    return out.getvalue()


def from_jpeg(data):
    """The photo, or None if the bytes aren't a usable JPEG."""
    try:
        image = Image.open(io.BytesIO(data), formats=["JPEG"])
        if image.width > 2000 or image.height > 2000:
            return None
        return fit(image)
    except Exception as e:
        print("[photo] ignored a photo that could not be read:", e, flush=True)
        return None
