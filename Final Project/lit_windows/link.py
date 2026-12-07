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
    def __init__(self, cfg, closed=False, opened_ms=0):
        self.me = cfg["house"]
        self.friend = next(house for house in HOUSES if house != self.me)
        key = hashlib.pbkdf2_hmac("sha256", cfg["secret"].encode(), ROOT.encode(), 300_000)
        self._box = Fernet(base64.urlsafe_b64encode(key))
        self._lock = threading.Lock()
        self._closed = closed
        self._opened_ms = opened_ms
        self._friend_closed = None
        self._friend_opened_ms = 0
        self._near = False
        self._friend_online = self._friend_near = False
        self._photo = None
        self._music_start = 0
        self._local_music_start = 0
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
                          (f"{ROOT}/{self.friend}/curtain", 1), (f"{ROOT}/music", 1), (f"{ROOT}/{self.me}/photo", 1), (f"{ROOT}/{self.me}/knock", 1)])
        with self._lock:
            self._connected = True
            self._publish_curtain()
            self._publish_near(self._near)
        client.publish(f"{ROOT}/{self.me}/online", "1", qos=1, retain=True)

    def _on_disconnect(self, client, userdata, flags, reason, properties):
        # We no longer know anything about the friend, so don't claim they are there.
        with self._lock:
            self._connected = self._friend_online = self._friend_near = False
            self._music_start = 0
            if self._friend_closed is False:
                self._friend_closed = None
            self._photo = None
        if reason.is_failure:
            print(f"[link] connection lost ({reason}), retrying", flush=True)

    def _on_message(self, client, userdata, msg):
        kind = msg.topic.rsplit("/", 1)[-1]
        if len(msg.payload) > MAX_MESSAGE_BYTES:
            return
        if kind == "music":
            data = self._open(msg.topic, msg.payload)
            if data and len(data) <= 15 and data.isdigit():
                with self._lock:
                    self._music_start = 0 if self._closed or self._friend_closed else int(data)
        elif kind == "curtain":
            data = self._open(msg.topic, msg.payload)
            if data is None:
                return
            state, _, timestamp = data.partition(b" ")
            if state not in (b"closed", b"open") or not timestamp.isdigit() or len(timestamp) > 15:
                return
            with self._lock:
                self._friend_closed = state == b"closed"
                self._friend_opened_ms = int(timestamp)
                if self._friend_closed or self._sharing():
                    self._local_music_start = 0
                if self._friend_closed:
                    self._photo = None
                    self._music_start = 0
        elif kind == "knock":
            print(f"[link] knock from {self.friend}", flush=True)
        elif kind == "online":
            with self._lock:
                self._friend_online = msg.payload == b"1"
                if self._sharing():
                    self._local_music_start = 0
        elif kind in ("near", "photo") and not (kind == "photo" and msg.retain):
            data = self._open(msg.topic, msg.payload)
            with self._lock:
                if data is None:
                    if kind == "near":
                        self._friend_near = False
                elif kind == "near":
                    self._friend_near = data == b"1"
                elif self._sharing():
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

    def _sharing(self):
        return self._connected and self._friend_online and not self._closed and self._friend_closed is False

    @property
    def sharing(self):
        with self._lock:
            return self._sharing()

    @property
    def friend_closed(self):
        with self._lock:
            return self._friend_closed

    def _publish_curtain(self):
        topic = f"{ROOT}/{self.me}/curtain"
        state = "closed" if self._closed else "open"
        self.client.publish(topic, self._seal(topic, f"{state} {self._opened_ms}".encode()), qos=1, retain=True)
        if self._closed:
            self._publish_music(0)

    def set_curtain(self, closed, opened_ms):
        with self._lock:
            self._closed, self._opened_ms = closed, opened_ms
            self._local_music_start = 0
            self._photo = None
            self._music_start = 0
            if self._connected:
                self._publish_curtain()

    @property
    def music_start(self):
        with self._lock:
            if self._closed or self._friend_closed:
                return 0
            if not self._sharing():
                return self._local_music_start
            if self._music_start > max(self._opened_ms, self._friend_opened_ms):
                return self._music_start
            return 0

    def set_music(self, start):
        with self._lock:
            if self._closed or self._friend_closed:
                return False
            if not self._sharing():
                self._local_music_start = start
                return True
            return self._publish_music(start)

    def _publish_music(self, start):
        topic = f"{ROOT}/music"
        return self.client.publish(topic, self._seal(topic, str(start).encode()), qos=1, retain=True).rc == mqtt.MQTT_ERR_SUCCESS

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
        if not self.sharing:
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
