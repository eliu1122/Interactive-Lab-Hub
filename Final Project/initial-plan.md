# Lit Windows: Initial Project Plan

**Yun-Chung Liu (yl4445) and Hong Yuan Cao (hc2343)** · Revised November 29, 2026

This is the plan we handed in before building. The [final documentation](README.md) describes what we built and how the plan changed.

## Concept

Lit Windows is a pair of small paper buildings for friends studying in separate rooms. Each building offers an ambient cue that a friend is at their desk and a button for sending a photo as a quick hello.

## Team

Each of us builds and tests one complete unit. Yun-Chung works on camera-based presence and hardware integration. Hong works on the MQTT connection and tests the second unit. Together we tune the interaction, test both directions, and prepare the demo and documentation.

## Interaction

- **Your window.** The color MiniPiTFT lights up when you sit down. You count as away after 30 seconds out of view.
- **Your friend's window.** The small OLED pulses while your friend is at their desk. Yellow film gives the monochrome display its color.
- **A photo hello.** Press the Qwiic button once to send one webcam photo. The button LED lights steadily for one second when sent and blinks if the send fails. When a photo arrives, the color screen shows it for 10 seconds. If you are away, it waits until you sit down.
- **Privacy.** Aim the webcam at the desk seat. The app keeps photos in memory and encrypts photos and presence messages before sending them through the course MQTT broker.

## Parts

Each building uses a Raspberry Pi 5 with a power supply, a USB webcam, an Adafruit MiniPiTFT 240×135 SPI display, a SparkFun 128×32 I²C OLED, a SparkFun Qwiic button, and Qwiic cabling. The enclosure uses cardboard or paper and yellow film over the OLED.

## Timeline

| Date | Goal |
|---|---|
| Week of Nov 30 | Finish hardware checks on both Pis, calibrate the seating threshold, and test presence and photos in both directions. |
| Dec 7 | Rehearse the demo, record the video, and finish the write-up. |
| Dec 8 | Final demo and submission. |

## Test and fallback

At each desk, check that the color display turns on when the user sits and turns off after they leave. Verify the friend's OLED pulses, the button gives feedback, and a photo received while away appears on return. Repeat with the two desks swapped. If one unit is unavailable, the other can demonstrate its physical interaction with a laptop running the simulated peer. Setup and calibration are in [the Lit Windows run guide](lit_windows/README.md).

## Original concept (November 9)

Our first concept was a small paper apartment building for a group of 3 to 5 friends, with one window per person:

- **Being there:** a chair sensor (force-sensitive resistor or proximity sensor) lights your window on every friend's building. It fades over about ten minutes after you leave, so "just left" looks different from "gone for the night."
- **Knocking:** tap a friend's window (MPR121 capacitive pad) and your preselected picture appears on their building. They can tap back.
- **Curtain:** a paper curtain over a micro switch means "I'm here, but don't knock."
- **Morning (maybe):** a row of tiny lights showing when each window was lit overnight.

Planned parts were NeoPixel LEDs behind vellum windows, an MPR121 with copper tape, small screens for pictures, micro switches, cardboard, and power supplies. The fallbacks were a toggle switch if the chair sensor was unreliable, preloaded pictures if knocks lagged, one shared screen if per-window screens were too many, and a laptop simulating the second building. The cut order was the morning row first, then the curtain.

### Storyboard

These drawings record that concept with several friends, tap-to-knock windows, and a curtain.


<img src="assets/storyboard-1.jpg" width="600" alt="Storyboard panels 1 to 3">

1. Eric begins a night studying alone and wonders if anyone else is studying.
2. Eric sits down, and his window lights up on his friends' buildings.
3. A glance at his building shows Pablo's and Daniel's windows lit, and Eric feels connected.

<img src="assets/storyboard-2.jpg" width="600" alt="Storyboard panels 4 to 6">

4. Daniel leaves his chair, and his window light gradually fades.
5. Eric taps Pablo's window to say a quick hello (a knock).
6. In Pablo's room, Eric's picture appears in his window. Pablo taps back, and Pablo's picture appears on Eric's building.

<img src="assets/storyboard-3.jpg" width="600" alt="Storyboard panel 7">

7. Time to focus: Eric closes his curtain. Sensing pauses, and Eric can't send knocks.

> **AI disclosure:** Claude Code assisted with the implementation and initial run guide. Codex assisted with the camera change and revised documentation.
