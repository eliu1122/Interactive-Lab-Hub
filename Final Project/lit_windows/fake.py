"""Stand-ins for the hardware, for trying the connection from a terminal (--fake).

Type s + Enter to sit down or leave, b + Enter to press the button.

AI Disclaimer: written with help from AI (Claude Code).
"""
import sys
import threading

from PIL import Image, ImageDraw


class Fakes:
    def __init__(self, name):
        self.name = name
        self.sitting = False
        self.presses = 0
        self.lines = threading.Thread(target=self._read, daemon=True)
        self.lines.start()

    def _read(self):
        for line in sys.stdin:
            if line.strip() == "s":
                self.sitting = not self.sitting
                print("[fake] sitting" if self.sitting else "[fake] left the chair", flush=True)
            elif line.strip() == "b":
                self.presses += 1


class FakeTft:
    def show(self, image):
        print("[fake] big screen ON", flush=True)

    def off(self):
        print("[fake] big screen OFF", flush=True)


class FakeOled:
    def __init__(self):
        self._mode = "off"

    @property
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, value):
        if value != self._mode:
            self._mode = value
            print(f"[fake] OLED {value}", flush=True)

    def close(self):
        pass


class FakeButton:
    def __init__(self, fakes):
        self.fakes = fakes

    def pressed(self):
        if self.fakes.presses:
            self.fakes.presses -= 1
            return True
        return False

    def feedback(self, sent, now):
        pass

    def update(self, now):
        pass

    def close(self):
        pass


class FakeCamera:
    def __init__(self, fakes):
        self.fakes = fakes

    def someone_close(self):
        return self.fakes.sitting

    def photo(self):
        img = Image.new("RGB", (640, 480), (40, 60, 120))
        ImageDraw.Draw(img).text((280, 230), self.fakes.name, fill=(255, 255, 255))
        return img

    def close(self):
        pass
