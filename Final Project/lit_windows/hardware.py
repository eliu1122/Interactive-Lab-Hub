"""The parts plugged into one Pi: MiniPiTFT, OLED, Qwiic button and webcam.

Any part that is missing prints a message and is skipped, so each can be tested alone.

AI Disclaimer: written with help from AI (Claude Code), building on our Lab 2, 4 and 5 code.
"""
import threading
import time

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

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


@lru_cache(maxsize=1)
def timer_font():
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 35)


def timer_window(background, seconds):
    image = background.copy()
    draw = ImageDraw.Draw(image)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    text = f"{minutes:02}:{secs:02}" if not hours else f"{hours}:{minutes:02}:{secs:02}"
    draw.rectangle((8, 42, image.width - 9, 92), fill=(70, 40, 15))
    draw.text((image.width // 2, 67), text, anchor="mm", font=timer_font(), fill=(255, 224, 152))
    return image


def curtain_picture():
    image = Image.new("RGB", logic.SCREEN, "#191722")
    draw = ImageDraw.Draw(image)
    draw.rectangle((67, 8, 173, 62), fill="#372331", outline="#d9af87", width=3)
    for x in range(72, 172, 10):
        draw.rounded_rectangle((x, 12, x + 7, 58), radius=3, fill="#a56069")
    draw.line((120, 12, 120, 58), fill="#372331", width=2)
    for y, text, size in [(84, "Your curtain is closed", 19), (112, "Bottom button to reopen", 14)]:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
        draw.text((120, y), text, anchor="mm", font=font, fill="#fff0df")
    return image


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


class ScreenButton:
    """Debounced MiniPiTFT button, active low."""

    def __init__(self, pin):
        import digitalio
        self.pin = digitalio.DigitalInOut(pin)
        self.pin.switch_to_input(pull=digitalio.Pull.UP)
        self.down = not self.pin.value
        self.last_press = 0.0

    def pressed(self, now):
        down = not self.pin.value
        edge = down and not self.down and now - self.last_press > 0.25
        self.down = down
        if edge:
            self.last_press = now
        return edge


def oled_curtain_frame(step):
    """Draw two pleated panels on the vertically mounted 32 by 128 window."""
    image = Image.new("1", (32, 128))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 31, 127), outline=1)
    draw.rectangle((1, 5, 30, 7), fill=1)
    width = min(16, 2 + step)
    for x in range(1, width):
        hem = 120 - (x % 4)
        for column in (x, 31 - x):
            draw.line((column, 8, column, hem), fill=1)
            if x % 4 == 2:
                draw.line((column, 11, column, hem - 3), fill=0)
    return image.transpose(Image.Transpose.ROTATE_90)


class Oled:
    """Show the peer's presence or curtain state on the vertical window."""

    def __init__(self):
        self.mode = "off"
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
        previous, last_frame = "off", None
        start = time.monotonic()
        while not self._stop.is_set():
            try:
                mode = self.mode
                now = time.monotonic()
                if mode != previous:
                    start, last_frame = now, None
                    if mode == "off":
                        self._blank()
                    elif mode == "pulse":
                        self.disp.contrast(0)
                        self.disp.fill(1)
                        self.disp.show()
                    else:
                        self.disp.contrast(110)
                    previous = mode
                if mode == "pulse":
                    self.disp.contrast(logic.pulse_level(now - start))
                elif mode == "closed":
                    frame = min(14, int((now - start) * 16))
                    if frame != last_frame:
                        self.disp.image(oled_curtain_frame(frame))
                        self.disp.show()
                        last_frame = frame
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
