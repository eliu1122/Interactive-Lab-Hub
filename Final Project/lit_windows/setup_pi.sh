#!/bin/bash
# Run on BOTH Pis:  bash setup_pi.sh
set -euo pipefail
cd "$(dirname "$0")"

sudo apt update
sudo apt install -y python3-venv python3-dev build-essential swig liblgpio-dev \
    i2c-tools v4l-utils ffmpeg fonts-dejavu-core

# The OLED and button use I2C, the MiniPiTFT uses SPI.
sudo raspi-config nonint do_i2c 0
sudo raspi-config nonint do_spi 0

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# Person detection model from Lab 5, converted once for the Pi.
if [ ! -d yolo26n_ncnn_model ]; then
    .venv/bin/python -c "from ultralytics import YOLO; YOLO('yolo26n.pt').export(format='ncnn', imgsz=320)"
fi

echo
echo "Done. Next: .venv/bin/python lit_windows.py --set-secret"
echo "If I2C or SPI was off before, reboot once: sudo reboot"
