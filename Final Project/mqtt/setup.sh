#!/bin/sh
set -eu
case "${1:-}" in hc2343|yl4445) ;; *) echo 'Usage: sh setup.sh hc2343|yl4445' >&2; exit 2;; esac
src=$(dirname "$0")
app="$HOME/litwindows"
mkdir -p "$app" "$HOME/.config/systemd/user" "$HOME/.config/litwindows"
python3 -m venv "$app/.venv"
"$app/.venv/bin/pip" -q install 'paho-mqtt==2.1.0'
if ! [ "$src/house.py" -ef "$app/house.py" ]; then
    install -m 644 "$src/house.py" "$app/house.py"
fi
python3 - "$1" <<'PY'
import getpass, json, os, sys, tempfile
from pathlib import Path
p = Path.home() / ".config/litwindows/mqtt.json"
if p.exists():
    cfg = json.loads(p.read_text())
else:
    with open("/dev/tty") as tty:
        print("Course MQTT username: ", end="", flush=True)
        username = tty.readline().strip()
    cfg = {"username": username, "password": getpass.getpass("Course MQTT password: ")}
cfg["house"] = sys.argv[1]
with tempfile.NamedTemporaryFile(mode="w", dir=p.parent, delete=False) as f:
    json.dump(cfg, f)
os.replace(f.name, p)
PY
install -m 644 "$src/litwindows.service" "$HOME/.config/systemd/user/"
sudo loginctl enable-linger "$(id -un)"
systemctl --user daemon-reload
systemctl --user enable --now litwindows.service
systemctl --user restart litwindows.service
