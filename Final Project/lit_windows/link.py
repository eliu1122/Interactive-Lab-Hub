"""The connection between the two Pis, over the course MQTT broker.

Uses Hong's setup: house IDs, login file and topic root from Lit-Windows-MQTT (house.py).
Hong's listener can keep running next to this; it uses a different client ID.

    <root>/<my house>/online      "1" / "0", retained. The broker sends "0" if the Pi drops off.
    <root>/<my house>/near        encrypted, retained. Is someone sitting at this desk?
    <root>/<friend's house>/photo encrypted JPEG, not retained.
    <root>/<friend's house>/knock the same message house.py sends, so its listener logs it.

Everyone in the class can read this broker, so photos and presence are encrypted with a
secret that only the two Pis know.

AI Disclaimer: written with help from AI (Claude Code), on top of Hong's house.py.
"""
import base64
import hashlib
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt
from cryptography.fernet import Fernet, InvalidToken

CONFIG = Path(os.environ.get("LITWINDOWS_CONFIG", Path.home() / ".config/litwindows/mqtt.json"))
ROOT = "IDD/litwindows/hc2343-yl4445"
HOUSES = ("hc2343", "yl4445")
BROKER = "farlab.infosci.cornell.edu"
MAX_MESSAGE_BYTES = 400_000


def load_config():
    try:
        cfg = json.loads(CONFIG.read_text())
    except FileNotFoundError:
        raise SystemExit(f"{CONFIG} is missing. Run Hong's setup first:  sh mqtt/setup.sh hc2343|yl4445")
    if cfg.get("house") not in HOUSES:
        raise SystemExit(f"Unknown house ID in {CONFIG}: {cfg.get('house')}")
    return cfg


def save_secret(secret):
    cfg = load_config()
    cfg["secret"] = secret
    with tempfile.NamedTemporaryFile(mode="w", dir=CONFIG.parent, delete=False) as f:
        json.dump(cfg, f)               # only this user can read the new file
    os.replace(f.name, CONFIG)


class Link:
    def __init__(self, cfg):
        self.me = cfg["house"]
        self.friend = next(house for house in HOUSES if house != self.me)
        key = hashlib.pbkdf2_hmac("sha256", cfg["secret"].encode(), ROOT.encode(), 300_000)
        self._box = Fernet(base64.urlsafe_b64encode(key))
        self._lock = threading.Lock()
        self._near = False
        self._friend_online = self._friend_near = False
        self._photo = None
        self._connected = False

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"litwindows-{self.me}-app")
        self.client.username_pw_set(cfg["username"], cfg["password"])
        self.client.will_set(f"{ROOT}/{self.me}/online", "0", qos=1, retain=True)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 10)
        self.client.connect_async(cfg.get("broker", BROKER), cfg.get("port", 1883), keepalive=15)
        self.client.loop_start()        # runs in the background and reconnects by itself

    # The topic is sealed in with the data, so a message copied to another topic is rejected.

    def _seal(self, topic, data):
        return self._box.encrypt(topic.encode() + b"\n" + data)

    def _open(self, topic, payload):
        try:
            name, data = self._box.decrypt(payload).split(b"\n", 1)
        except (InvalidToken, ValueError):
            print(f"[link] can't decrypt {topic}. Is the secret the same on both Pis?", flush=True)
            return None
        return data if name == topic.encode() else None

    def _publish_near(self, near):
        topic = f"{ROOT}/{self.me}/near"
        self.client.publish(topic, self._seal(topic, b"1" if near else b"0"), qos=1, retain=True)

    # --- called by paho, in its own thread ---

    def _on_connect(self, client, userdata, flags, reason, properties):
        if reason.is_failure:
            print(f"[link] the broker refused the connection: {reason}", flush=True)
            return
        print(f"[link] connected as {self.me}", flush=True)
        client.subscribe([(f"{ROOT}/{self.friend}/online", 1), (f"{ROOT}/{self.friend}/near", 1),
                          (f"{ROOT}/{self.me}/photo", 1), (f"{ROOT}/{self.me}/knock", 1)])
        with self._lock:
            self._connected = True
            near = self._near
        self._publish_near(near)
        client.publish(f"{ROOT}/{self.me}/online", "1", qos=1, retain=True)

    def _on_disconnect(self, client, userdata, flags, reason, properties):
        # We no longer know anything about the friend, so don't claim they are there.
        with self._lock:
            self._connected = self._friend_online = self._friend_near = False
        if reason.is_failure:
            print(f"[link] connection lost ({reason}), retrying", flush=True)

    def _on_message(self, client, userdata, msg):
        kind = msg.topic.rsplit("/", 1)[-1]
        if len(msg.payload) > MAX_MESSAGE_BYTES:
            return
        if kind == "knock":
            print(f"[link] knock from {self.friend}", flush=True)
        elif kind == "online":
            with self._lock:
                self._friend_online = msg.payload == b"1"
        elif kind in ("near", "photo") and not (kind == "photo" and msg.retain):
            data = self._open(msg.topic, msg.payload)
            with self._lock:
                if data is None:
                    if kind == "near":
                        self._friend_near = False
                elif kind == "near":
                    self._friend_near = data == b"1"
                else:
                    self._photo = data

    # --- called by the main program ---

    @property
    def connected(self):
        with self._lock:
            return self._connected

    @property
    def friend_online(self):
        with self._lock:
            return self._friend_online

    @property
    def friend_here(self):
        with self._lock:
            return self._friend_online and self._friend_near

    def send_near(self, near):
        with self._lock:
            if near == self._near:
                return
            self._near = near
            connected = self._connected
        if connected:       # otherwise _on_connect sends it
            self._publish_near(near)

    def send_photo(self, jpeg):
        """True if it was handed to the broker. A friend who is offline would never get it."""
        if not self.friend_online:
            return False
        topic = f"{ROOT}/{self.friend}/photo"
        sealed = self._seal(topic, jpeg)
        if len(sealed) > MAX_MESSAGE_BYTES:
            return False
        if self.client.publish(topic, sealed, qos=1).rc != mqtt.MQTT_ERR_SUCCESS:
            return False
        knock = {"from": self.me, "id": uuid.uuid4().hex,
                 "time": datetime.now(timezone.utc).isoformat()}
        self.client.publish(f"{ROOT}/{self.friend}/knock", json.dumps(knock), qos=1)
        return True

    def take_photo(self):
        """The newest photo from the friend, once; None if there isn't one."""
        with self._lock:
            photo, self._photo = self._photo, None
        return photo

    def close(self):
        if self.connected:
            self._publish_near(False)
            info = self.client.publish(f"{ROOT}/{self.me}/online", "0", qos=1, retain=True)
            try:
                info.wait_for_publish(timeout=2)
            except (RuntimeError, ValueError):
                pass
        self.client.disconnect()
        self.client.loop_stop()
