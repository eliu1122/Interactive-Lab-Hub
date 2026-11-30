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
from link import Link, load_config, save_secret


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

    if args.fake:
        import fake
        fakes = fake.Fakes(cfg["house"])
        tft, oled = fake.FakeTft(), fake.FakeOled()
        button, camera = fake.FakeButton(fakes), fake.FakeCamera(fakes)
        window = None
    else:
        import hardware
        tft, oled, button = hardware.Tft(), hardware.Oled(), hardware.Button()
        camera = hardware.Camera(args.camera, args.near_height, args.calibrate)
        window = hardware.window_picture()

    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)

    link = Link(cfg)
    presence, screen = logic.Presence(), logic.BigScreen()
    showing = ("off", None)
    friend_was_here = False

    try:
        while True:
            now = time.monotonic()

            was_near = presence.near
            near = presence.update(camera.someone_close(), now)
            if near != was_near:
                print("[me] sitting" if near else "[me] gone", flush=True)
            link.send_near(near)

            friend_here = link.friend_here
            if friend_here != friend_was_here:
                print(f"[{link.friend}] {'sitting' if friend_here else 'not there'}", flush=True)
                friend_was_here = friend_here
            oled.on = friend_here

            if button.pressed():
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
            if data:
                picture = logic.from_jpeg(data)
                if picture is not None:
                    print(f"[photo] received {len(data)} bytes", flush=True)
                    screen.receive(picture)

            # Only redraw when what should be on the screen changes.
            mode = screen.update(near, now)
            wanted = (mode, screen.photo if mode == "photo" else None)
            if wanted[0] != showing[0] or wanted[1] is not showing[1]:
                print(f"[big screen] {mode}", flush=True)
                if mode == "off":
                    tft.off()
                else:
                    tft.show(screen.photo if mode == "photo" else window)
                showing = wanted

            time.sleep(0.02)
    except KeyboardInterrupt:
        print("\nstopping")
    finally:
        link.close()
        camera.close()
        oled.close()
        button.close()
        tft.off()


if __name__ == "__main__":
    main()
