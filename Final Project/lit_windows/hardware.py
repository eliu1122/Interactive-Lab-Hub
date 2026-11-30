"""The parts plugged into one Pi: MiniPiTFT, OLED, Qwiic button and webcam.

Any part that is missing prints a message and is skipped, so each can be tested alone.

AI Disclaimer: written with help from AI (Claude Code), building on our Lab 2, 4 and 5 code.
"""
import threading
import time

from PIL import Image, ImageDraw

import logic


def window_picture():
    """A lit window with a cross frame, shown while I am sitting."""
    img = Image.new("RGB", logic.SCREEN, (255, 190, 70))
    draw = ImageDraw.Draw(img)
    w, h = logic.SCREEN
    frame = (70, 40, 15)
    draw.rectangle((0, 0, w - 1, h - 1), outline=frame, width=8)
    draw.rectangle((w // 2 - 3, 0, w // 2 + 3, h), fill=frame)
    draw.rectangle((0, h // 2 - 3, w, h // 2 + 3), fill=frame)
    return img


class Tft:
    """Adafruit MiniPiTFT 240x135, the big screen."""

    def __init__(self):
        self.disp = None
        try:
            import adafruit_rgb_display.st7789 as st7789
            import board
            import digitalio
            self.disp = st7789.ST7789(
                board.SPI(), cs=digitalio.DigitalInOut(board.D5),
                dc=digitalio.DigitalInOut(board.D25), rst=None, baudrate=64000000,
                width=135, height=240, x_offset=53, y_offset=40)
            self.backlight = digitalio.DigitalInOut(board.D22)
            self.backlight.switch_to_output()
            self.off()
        except Exception as e:
            self.disp = None
            print("[tft] not available:", e, flush=True)

    def show(self, image):
        if self.disp:
            self.disp.image(image, 90)
            self.backlight.value = True

    def off(self):
        if self.disp:
            self.backlight.value = False
            self.disp.image(Image.new("RGB", logic.SCREEN), 90)


class Oled:
    """SparkFun 128x32 OLED. Pulses in its own thread while `on` is True.

    The panel is one color, so the yellow comes from a yellow film or paper over it.
    """

    def __init__(self):
        self.on = False
        self._stop = threading.Event()
        self._thread = None
        try:
            import adafruit_ssd1306
            import board
            self.disp = adafruit_ssd1306.SSD1306_I2C(128, 32, board.I2C())
            self._blank()
        except Exception as e:
            print("[oled] not available:", e, flush=True)
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _blank(self):
        self.disp.fill(0)
        self.disp.show()

    def _run(self):
        lit, start = False, 0.0
        while not self._stop.is_set():
            try:
                if self.on and not lit:
                    self.disp.contrast(0)
                    self.disp.fill(1)
                    self.disp.show()
                    lit, start = True, time.monotonic()
                elif not self.on and lit:
                    self._blank()
                    lit = False
                if lit:
                    self.disp.contrast(logic.pulse_level(time.monotonic() - start))
            except OSError:         # a loose I2C cable shouldn't stop the pulse for good
                time.sleep(0.5)
            time.sleep(0.04)

    def close(self):
        if self._thread:
            self._stop.set()
            self._thread.join(timeout=2)
            try:
                self._blank()
            except OSError:
                pass


class Button:
    """SparkFun Qwiic Button. pressed() is True once per press."""

    def __init__(self):
        self.button = None
        self._down = False
        self._led_until = 0.0
        self._blink = False
        self._led = None
        try:
            import qwiic_button
            button = qwiic_button.QwiicButton()
            if button.begin():
                self.button = button
                self._down = bool(button.is_button_pressed())
                self._set_led(False)
            else:
                print("[button] not found, check the Qwiic cable", flush=True)
        except Exception as e:
            self.button = None
            print("[button] not available:", e, flush=True)

    def pressed(self):
        if not self.button:
            return False
        try:
            down = bool(self.button.is_button_pressed())
        except OSError:
            return False
        first = down and not self._down
        self._down = down
        return first

    def feedback(self, sent, now):
        """Steady light for one second = sent; blinking = not sent."""
        self._led_until, self._blink = now + 1.0, not sent

    def update(self, now):
        on = now < self._led_until and (not self._blink or int(now * 6) % 2 == 0)
        self._set_led(on)

    def _set_led(self, on):
        if self.button and on != self._led:
            try:
                (self.button.LED_on(120) if on else self.button.LED_off())
                self._led = on
            except OSError:
                pass

    def close(self):
        self._set_led(False)


class Camera:
    """USB webcam + the Lab 5 YOLO model, in its own thread.

    A camera can't measure distance, so "close" means a person's box fills at least
    `near_height` of the picture's height.
    """

    STALE_SECONDS = 5.0

    def __init__(self, index, near_height, calibrate=False):
        self.near_height, self.calibrate = near_height, calibrate
        self._lock = threading.Lock()
        self._frame, self._close, self._time = None, False, 0.0
        self._stop = threading.Event()
        self._thread = None
        try:
            import cv2
            from ultralytics import YOLO
            self.cv2 = cv2
            self.model = YOLO("yolo26n_ncnn_model", task="detect")
        except Exception as e:
            print("[camera] not available:", e, flush=True)
            return
        self.index = index
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _open(self):
        cap = self.cv2.VideoCapture(self.index)
        cap.set(self.cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(self.cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(self.cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _run(self):
        cap = self._open()
        while not self._stop.is_set():
            try:
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError("could not read from the webcam")
                result = self.model.predict(frame, imgsz=320, conf=0.4, classes=[0],
                                            verbose=False)[0]
                heights = [float(y2 - y1) / frame.shape[0]
                           for _, y1, _, y2 in result.boxes.xyxy.tolist()]
                tallest = max(heights, default=0.0)
                if self.calibrate:
                    print(f"[camera] tallest person: {tallest:.2f} of the picture "
                          f"({'close' if tallest >= self.near_height else 'not close'})", flush=True)
                with self._lock:
                    self._frame = frame
                    self._close = tallest >= self.near_height
                    self._time = time.monotonic()
            except Exception as e:
                print("[camera]", e, "- trying again", flush=True)
                cap.release()
                self._stop.wait(2)
                cap = self._open()
        cap.release()

    def _fresh(self):
        return self._frame is not None and time.monotonic() - self._time < self.STALE_SECONDS

    def someone_close(self):
        with self._lock:
            return self._fresh() and self._close

    def photo(self):
        with self._lock:
            frame = self._frame.copy() if self._fresh() else None
        if frame is None:
            return None
        return Image.fromarray(self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2RGB))

    def close(self):
        if self._thread:
            self._stop.set()
            self._thread.join(timeout=3)
