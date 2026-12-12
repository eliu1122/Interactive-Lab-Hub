# Lit Windows: running it on two Pis

Both Pis run the same code and talk through the course MQTT broker, using the connection from Hong's `Lit-Windows-MQTT` (`house.py`). Hong's listener service can stay on.

| Part | What it does |
|---|---|
| Adafruit MiniPiTFT (big screen) | On while **you** are sitting. Shows your friend's photo for 10 seconds. Closing your curtain shows a privacy notice here. |
| SparkFun OLED 128×32 (small screen) | Pulses while your **friend** is sitting. When your friend closes their curtain, two panels slide together and stay closed until they reopen it. |
| Qwiic button | One press takes one photo and sends it. Steady light means sent; blinking means not sent. |
| USB webcam | Notices when someone is close, and takes the photo. |

A photo that arrives while you are away waits until you sit down. Photos are kept in memory only and never saved to a file. Anyone in the class can read the course broker, so photos and presence are encrypted with a secret only our two Pis share. Others can still see whether a Pi is online and when someone knocks.

## 1. Install (both Pis)

```bash
cd ~/Interactive-Lab-Hub/Final\ Project/lit_windows
bash setup_pi.sh
```

Then check the parts:

```bash
i2cdetect -y 1              # expect 3c (OLED) and 6f (button)
v4l2-ctl --list-devices     # expect the webcam
```

## 2. Set the shared secret (both Pis)

Needs Hong's `sh mqtt/setup.sh hc2343` (or `yl4445`) to have been run on this Pi already. Use the same secret on both Pis.

```bash
source .venv/bin/activate
python lit_windows.py --set-secret
```

Deleting `~/.config/litwindows/mqtt.json` also deletes the secret, so set it again if you redo Hong's setup.

## 3. Check that they can talk (both Pis)

```bash
python lit_windows.py --fake
```

Type `s` to sit or leave: the other Pi should print `OLED pulse`. Type `b` to press the button: it should print `[photo] received`. "Can't decrypt" means the secrets differ.

## 4. Choose the "close" distance (each Pi)

The camera can't measure distance, so "close" means you fill enough of the picture's height.

```bash
sudo systemctl stop piscreen        # if the Lab 2 service is installed
source .venv/bin/activate
python lit_windows.py --calibrate
```

Sit down, then stand back, and pick a number between the two. Pass it with `--near-height` (default 0.5).

After a reboot, stop `piscreen` again before starting Lit Windows if that service starts automatically. Restart Lit Windows after reconnecting a display or the button so it can initialize the hardware. Run one instance per house.

## 5. Run (both Pis)

```bash
python lit_windows.py
```

> **AI Disclaimer:** The code and these instructions were written with help from AI (Claude Code). The interaction design is ours.

### Hong’s boot service and curtain

On Hong’s Pi the user service starts the app at boot. To reproduce that setup,
clone the course repo at `~/Interactive-Lab-Hub` and complete the manual test
above. Stop the manually launched app with Ctrl+C. From the `lit_windows`
directory, install the override for the service created by `mqtt/setup.sh`.

```bash
mkdir -p ~/.config/systemd/user/litwindows.service.d
cp boot.conf ~/.config/systemd/user/litwindows.service.d/boot.conf
systemctl --user daemon-reload
systemctl --user restart litwindows.service
systemctl --user status litwindows.service
```

The service runs `start-house.sh`, which waits for the shared secret if needed.
Use the lower MiniPiTFT button to toggle the curtain. Closing it releases the
webcam, clears waiting photos, and reports away. Reopening resumes detection.
Run `sudo journalctl -t litwindows -f` to watch the service.

### Sitting timer and shared music

The large window counts up from confirmed arrival. After three seconds away the session resets. Incoming photos temporarily cover the timer while it continues counting.

Press the top MiniPiTFT button (GPIO23) on either upgraded house to play or stop *After the Rain* on both. Both Pis use the same bundled 76 BPM instrumental lo-fi track and an encrypted MQTT playback timestamp. A house reconnecting during the track joins at the current position. Playback ends at the end of the track. Each Pi needs a working default playback output, such as a USB speaker or HDMI monitor with speakers. The button on GPIO24 still controls the curtain.
