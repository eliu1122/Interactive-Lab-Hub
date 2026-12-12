# Lit Windows: Final Project Documentation

**Yun-Chung Liu (yl4445) and Hong Yuan Cao (hc2343)** · Interactive Device Design, Fall 2026

We built Lit Windows for friends who study in separate rooms. Each friend keeps a small 3D-printed house on their desk. When you sit down, a window on your friend's house begins to glow. You can send a photo with one press, start the same song in both rooms, or close your curtain for privacy.

## Contents

1. [Project plan](#1-project-plan)
2. [Functioning project](#2-functioning-project)
3. [Design process](#3-design-process)
4. [Archive of code and design files](#4-archive-of-code-and-design-files)
5. [Watch the testing demo (1:40)](#5-video-of-testing)

---

## 1. Project plan

Our [initial plan and storyboards](initial-plan.md) show the apartment building we first imagined. The timeline below follows that idea through to the two houses we built.

### Big idea

During finals, a late-night “still up?” text interrupts the friend you're hoping to study alongside. We wanted something closer to glancing across a courtyard and seeing a light on. With Lit Windows, you can see at a glance that a friend is at their desk and decide whether to wave hello.

### Timeline

| Date | Planned | What happened |
|---|---|---|
| Nov 9 | Concept and storyboard | Apartment building concept for 3 to 5 friends, with a chair sensor, capacitive knock pads, and a curtain switch. |
| Nov 11 | Project plan | Split the work by feature, with one building each. |
| Nov 29 | Revised plan | Cut down to two houses. A webcam with person detection replaced the chair sensor, and one button replaced the knock pads. The first working program ran on both Pis. |
| Nov 30 | MQTT link | Hong's MQTT bundle connected both houses through the course broker, and a listener service ran on each Pi. |
| Early Dec | Features and enclosure | Added auto-start at boot, the curtain button, a sitting timer, shared music, and the curtain animation on the friend's OLED. The cardboard enclosure was replaced by a 3D-printed house. |
| Dec 8 | Final demo | Recorded both houses working side by side. |

### Parts needed (per house)

| Part | Role |
|---|---|
| Raspberry Pi 5 and power supply | Runs the program |
| USB webcam | Detects when you are sitting close and takes the photo. It looks out through the hole in the roof. |
| Adafruit MiniPiTFT 240×135 (SPI) with two built-in buttons | Big window: your own window and incoming photos. Top button (GPIO23) plays music, bottom button (GPIO24) toggles the curtain. |
| SparkFun Qwiic OLED 128×32 (I²C, 0x3C), behind yellow film | Small window: your friend's presence |
| SparkFun Qwiic button with LED (I²C, 0x6F) | Sends a photo. The LED shows whether it was sent. |
| Qwiic cables | Connect the OLED and the button |
| Speaker (USB or HDMI monitor audio) | Plays the shared music track |
| 3D-printed house (see [section 4](#3d-printed-house)) | Holds everything |

### Fallback plan

- **Person detection is unreliable:** raise or lower `--near-height`, or point the camera straight at the seat. (This replaced the toggle switch we first planned as a chair-sensor fallback.)
- **One house is not working:** run the other house against `python lit_windows.py --fake` on a laptop, which simulates the friend's sitting and button presses.
- **A hardware part fails:** the program prints a message, skips that part, and keeps running the rest, so the demo can go on with fewer outputs.
- **The broker is unreachable:** the houses still work locally. The big window and timer follow you, and music plays locally. Sharing resumes when the connection returns.
- **Running out of time:** we cut the multi-friend building, capacitive knocks, and the overnight history row, and kept presence, the photo hello, and the curtain as the core.

---

## 2. Functioning project

Each house runs the same program, [lit_windows/lit_windows.py](lit_windows/lit_windows.py). The two houses talk through the course MQTT broker.

| On your house | What it does |
|---|---|
| **Big window** (color MiniPiTFT) | Lights up as a warm, framed window once you have been sitting for 1 second. A timer counts how long you have been sitting. It turns off when you have been out of view for 3 seconds. A photo from your friend appears here for 10 seconds. If you are away when it arrives, it waits until you sit down. |
| **Small window** (yellow OLED) | Pulses slowly, like breathing, while your friend is at their desk. When your friend closes their curtain, two panels slide shut and stay closed until they reopen it. |
| **Front button** (Qwiic, green) | One press takes one webcam photo and sends it to your friend. The LED stays lit when the photo was sent and blinks when it was not. |
| **Top screen button** | Plays or stops *After the Rain*, an original lo-fi instrumental, in both rooms at the same position. A house that reconnects mid-track joins at the current point. |
| **Bottom screen button** | Closes or opens your curtain. While it is closed, the webcam is released, waiting photos are cleared, your friend sees you as away, and the big window shows a curtain notice. |

**Privacy.** The two Pis share a secret that encrypts presence, photos, curtain state, and music timing. Each encrypted message includes its topic so the receiving Pi can check it. Photos stay in memory. Others on the course broker can see when a Pi is online and which house sent a knock and when.

Setup, calibration, and run commands are in the [run guide](lit_windows/README.md).

---

## 3. Design process

### From apartment building to two houses

The [first concept](initial-plan.md#original-concept-november-9) was a paper apartment building shared by 3 to 5 friends, with a window per person. While planning the build we cut it down to two units, one each. That way each of us owned a complete, testable device, and every feature could be tested in both directions.

### Sensing presence: chair sensor → webcam

We first planned to put a force-sensitive resistor under the seat cushion. A USB webcam let us reuse the YOLO person detector from Lab 5, take a photo with the same hardware, and leave the chair free of wires.

We estimate how close someone is by how much of the frame they fill. The default threshold is half the frame height. We used `--calibrate` to choose a threshold at each desk. To keep the window from flickering, the [presence logic](lit_windows/logic.py) waits for one full second of detection before lighting it. We shortened the planned 30-second absence delay to three seconds. At that point the window goes dark and the sitting timer resets.

### Knocking: capacitive pads → one button and a photo

Tapping a friend's window needed a pad and a screen for every window. With only two houses, one Qwiic button was clearer. We also changed the hello from a preselected picture to a live photo, which feels more like waving through a window. Its LED shows whether the photo was sent, since the sender can't see the other room.

### Showing presence: LEDs → two screens

Instead of LEDs behind vellum, each house has two windows with different jobs. The color MiniPiTFT is your own window, and it doubles as the photo frame. The small OLED is your friend's window. Yellow film gives the monochrome OLED a warm, lamp-lit color, and the slow pulse reads as "someone is home" without being distracting.

### Additions after the first working version

Once both houses talked reliably, we added:

- **Auto-start** at boot, through a systemd drop-in ([boot.conf](lit_windows/boot.conf), [start-house.sh](lit_windows/start-house.sh)), so a house works as soon as it is plugged in.
- **Curtain button.** We kept the curtain from the original storyboard, but as a screen button instead of a paper curtain. Your friend sees an animated curtain on their OLED.
- **Sitting timer** on the big window, a quiet record of how long you have been studying.
- **Shared music.** One button starts the same track in both rooms, synced by an encrypted start timestamp. It still works locally when the friend's house is offline.

### Enclosure: cardboard → 3D print

The plan called for a cardboard or paper building. For the final version we designed a 3D-printed house. Its front panel has cut-outs for the MiniPiTFT window, the OLED window, the button, and a decorative door. The roof gable has a hole for the webcam, and the back is open for the Pi and cables. In the demo we printed the roofs in pink and blue so the two houses are easy to tell apart.

---

## 4. Archive of code and design files

Everything needed to rebuild the project is in this folder.

### Code

| File | Purpose |
|---|---|
| [lit_windows/lit_windows.py](lit_windows/lit_windows.py) | Main program and loop. Options: `--set-secret`, `--calibrate`, `--fake`, `--near-height`, `--camera` |
| [lit_windows/logic.py](lit_windows/logic.py) | Hardware-free rules: presence debouncing, big-screen states, OLED pulse, photo resizing |
| [lit_windows/hardware.py](lit_windows/hardware.py) | MiniPiTFT, OLED (including the curtain animation), Qwiic button, screen buttons, and webcam with YOLO |
| [lit_windows/link.py](lit_windows/link.py) | Encrypted MQTT link: presence, photos, curtain, and music timing |
| [lit_windows/music.py](lit_windows/music.py) and [After the Rain.wav](<lit_windows/After the Rain.wav>) | Synced playback of the shared track |
| [lit_windows/fake.py](lit_windows/fake.py) | Keyboard stand-ins for the hardware (`--fake`) |
| [lit_windows/test_logic.py](lit_windows/test_logic.py), [test_music_link.py](lit_windows/test_music_link.py) | Unit tests: presence, photo timing, JPEG handling, music link |
| [lit_windows/setup_pi.sh](lit_windows/setup_pi.sh), [requirements.txt](lit_windows/requirements.txt) | Installs packages, turns on I²C and SPI, and exports the YOLO model |
| [lit_windows/boot.conf](lit_windows/boot.conf), [start-house.sh](lit_windows/start-house.sh) | Starts the house at boot |
| [mqtt/](mqtt/) | Hong's MQTT setup: saves broker login and house ID (`setup.sh`), plus a listener service (`house.py`, `litwindows.service`) |

**Topics.** All topics are under `IDD/litwindows/hc2343-yl4445/`. Each house publishes `<house>/online`, `<house>/near` and `<house>/curtain`, all retained. Photos go to `<friend>/photo`, with a separate notification on `<friend>/knock`. Both houses use the `music` topic to synchronize playback. The `near`, `curtain`, `photo`, and `music` payloads use Fernet encryption.

**To rebuild:** follow the [run guide](lit_windows/README.md). In short:

```bash
sh mqtt/setup.sh yl4445            # or hc2343 on the other Pi
cd lit_windows && bash setup_pi.sh
source .venv/bin/activate
python lit_windows.py --set-secret # same secret on both Pis
python lit_windows.py
```

### 3D-printed house

Files are in [Final Project Pictures and Demo/](<Final Project Pictures and Demo/>).

| File | What it is |
|---|---|
| [Lit Windows House - A - brown parts (1 colour).3mf](<Final Project Pictures and Demo/Lit Windows House - A - brown parts (1 colour).3mf>) | Print plate A, one filament: the brown structural parts (frame, floor, and the plate with standoffs for the Pi) |
| [Lit Windows House - B - front and roof (2 colours).3mf](<Final Project Pictures and Demo/Lit Windows House - B - front and roof (2 colours).3mf>) | Print plate B, two filaments: the roof gable with the camera hole, and the front panel with window, door, and button cut-outs |
| [two-file-plates.png](<Final Project Pictures and Demo/two-file-plates.png>) | Preview of plates A and B |
| [Lit Windows House - X1C - coloured.3mf](<Final Project Pictures and Demo/Lit Windows House - X1C - coloured.3mf>) | The complete, colored house model, set up for a Bambu Lab X1C |
| [house-coloured.png](<Final Project Pictures and Demo/house-coloured.png>) | Render of the assembled house |

Use plates A and B on a single-color printer. Use the X1C file to print the whole house in color in one job.

<img src="Final%20Project%20Pictures%20and%20Demo/house-coloured.png" width="420" alt="Render of the assembled house: red roof with camera hole, beige front with screen window, OLED window, door and green button, brown frame">
<img src="Final%20Project%20Pictures%20and%20Demo/two-file-plates.png" width="100%" alt="Print plates: File A with four brown parts in one colour, File B with the red roof gable and beige front panel">

---

## 5. Video of testing

[![Open the 1:40 captioned testing demo with both Lit Windows houses](assets/demo-thumbnail.jpg)](Final%20Project%20Pictures%20and%20Demo/Demo%20Video.mp4?raw=true)

Select the image to open the MP4. If your browser downloads it, open the file in your video player. English captions are part of the picture.

We sat on opposite sides of a cardboard divider, each with one house, and tried the interactions in both directions.

- When one of us sits down, the big window on that desk lights up and the small window on the other desk starts to pulse.
- Around **1:02**, we lift the blue roof to move the camera away from its user. The window goes dark, then lights up again when the camera faces the desk.
- Around **1:27**, a press on the front button sends a photo to the other house. The green LED confirms the send.

We also checked three things at our desks during the build.

- `python -m unittest test_logic test_music_link` covers presence timing, photo display timing, JPEG handling, and the music link.
- In `--fake` mode, we checked that the two Pis could exchange encrypted MQTT messages before connecting the hardware.
- At each desk, we ran `--calibrate` to set the sitting threshold for that camera angle.

---

> **AI disclosure.** Codex helped with the camera change and edited the documentation. The interaction design, hardware, enclosure, and testing are ours.
