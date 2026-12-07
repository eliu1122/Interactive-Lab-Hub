"""
Lit Windows: run the same command on both Pis.

    python lit_windows.py --set-secret    # once per Pi, the same secret on both
    python lit_windows.py

Each Pi knows which house it is (hc2343 or yl4445) from Hong's setup.sh.

    Big screen (MiniPiTFT): on while I am sitting. Shows my friend's photo for 10 seconds.
    Small screen (OLED):    pulses while my friend is sitting.
    Button:                 takes one photo and sends it to my friend.

    --calibrate   print how much of the picture you fill, to choose --near-height
    --fake        no hardware; type s (sit / leave) or b (button) and press Enter

AI Disclaimer: written with help from AI (Claude Code).
"""
import argparse
import getpass
import signal
import time

import logic
from music import Music
from link import CONFIG, Link, load_config, save_secret


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--set-secret", action="store_true")
    p.add_argument("--camera", type=int, default=0, help="try 1 or 2 if the webcam isn't found")
    p.add_argument("--near-height", type=float, default=0.5,
                   help="how much of the picture's height a person must fill to count as close")
    p.add_argument("--calibrate", action="store_true")
    p.add_argument("--fake", action="store_true")
    return p.parse_args()


def main():
    args = parse_args()
    if args.set_secret:
        secret = getpass.getpass("Secret shared by both Pis (12 characters or more): ")
        if len(secret) < 12:
            raise SystemExit("Too short. Nothing was saved.")
        save_secret(secret)
        print("Saved. Use the same secret on the other Pi.")
        return
    cfg = load_config()
    if not cfg.get("secret"):
        raise SystemExit("Set the shared secret first:  python lit_windows.py --set-secret")

    music_button = None
    curtain_button = None
    curtain_flag = CONFIG.with_name("curtain-closed")
    closed = not args.fake and curtain_flag.exists()
    open_flag = CONFIG.with_name("curtain-opened")
    opened_ms = open_flag.stat().st_mtime_ns // 1_000_000 if open_flag.exists() else 0
    if args.fake:
        import fake
        fakes = fake.Fakes(cfg["house"])
        tft, oled = fake.FakeTft(), fake.FakeOled()
        button, camera = fake.FakeButton(fakes), fake.FakeCamera(fakes)
        window = None
    else:
        import hardware
        tft, oled, button = hardware.Tft(), hardware.Oled(), hardware.Button()
        import board
        curtain_button = hardware.ScreenButton(board.D24)
        music_button = hardware.ScreenButton(board.D23)
        camera = None if closed else hardware.Camera(args.camera, args.near_height, args.calibrate)
        window = hardware.window_picture()

    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)

    music = Music() if not args.fake else None
    link = Link(cfg, closed, opened_ms)
    presence, screen = logic.Presence(), logic.BigScreen()
    showing = ("off", None)
    friend_was_here = False

    try:
        while True:
            now = time.monotonic()

            if curtain_button and curtain_button.pressed(now):
                closed = not closed
                if closed:
                    curtain_flag.touch(mode=0o600)
                    link.set_curtain(True, opened_ms)
                    if music:
                        music.update(0, time.time())
                    camera.close()
                    camera = None
                    presence, screen = logic.Presence(), logic.BigScreen()
                    link.send_near(False)
                else:
                    open_flag.touch(mode=0o600)
                    opened_ms = open_flag.stat().st_mtime_ns // 1_000_000
                    link.set_curtain(False, opened_ms)
                    curtain_flag.unlink(missing_ok=True)
                    camera = hardware.Camera(args.camera, args.near_height, args.calibrate)
                print("[curtain] " + ("closed" if closed else "open"), flush=True)

            peer_closed = link.friend_closed
            sharing = link.sharing
            if music:
                wall_time = time.time()
                start = link.music_start
                if music_button.pressed(now):
                    link.set_music(0 if music.current(start, wall_time) else int(wall_time * 1000))
                music.update(start, wall_time)

            was_near = presence.near
            near = presence.update(camera is not None and camera.someone_close(), now)
            if near != was_near:
                print("[me] sitting" if near else "[me] gone", flush=True)
            link.send_near(near and sharing)

            friend_here = link.friend_here
            if friend_here != friend_was_here:
                print(f"[{link.friend}] {'sitting' if friend_here else 'not there'}", flush=True)
                friend_was_here = friend_here
            oled.mode = "closed" if peer_closed else ("pulse" if friend_here and sharing else "off")

            if button.pressed() and sharing:
                picture = camera.photo()
                sent = picture is not None and link.send_photo(logic.to_jpeg(picture))
                if sent:
                    print("[photo] sent", flush=True)
                elif picture is None:
                    print("[photo] not sent: no picture from the camera", flush=True)
                else:
                    print(f"[photo] not sent: {link.friend} is not connected", flush=True)
                button.feedback(sent, now)
            button.update(now)

            data = link.take_photo()
            if not sharing and screen.photo is not None:
                screen = logic.BigScreen()
            if data and sharing:
                picture = logic.from_jpeg(data)
                if picture is not None:
                    print(f"[photo] received {len(data)} bytes", flush=True)
                    screen.receive(picture)

            # Only redraw when what should be on the screen changes.
            mode = screen.update(near, now)
            if closed:
                mode = "closed"
            seconds = int(now - presence.sitting_since) if near else 0
            wanted = (mode, screen.photo if mode == "photo" else None, seconds if mode == "window" else 0)
            if wanted != showing:
                if mode != showing[0]:
                    print(f"[big screen] {mode}", flush=True)
                if mode == "off":
                    tft.off()
                elif mode == "closed":
                    tft.show(hardware.curtain_picture() if not args.fake else None)
                else:
                    image = screen.photo if mode == "photo" else window
                    if mode == "window" and not args.fake:
                        image = hardware.timer_window(window, seconds)
                    tft.show(image)
                showing = wanted

            time.sleep(0.02)
    except KeyboardInterrupt:
        print("\nstopping")
    finally:
        if music:
            music.stop()
        link.close()
        if camera is not None:
            camera.close()
        oled.close()
        button.close()
        tft.off()


if __name__ == "__main__":
    main()
