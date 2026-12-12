"""Lit Windows MQTT transport. Each house listens on its own topic."""
import argparse
import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

CONFIG = Path.home() / ".config/litwindows/mqtt.json"
ROOT = "IDD/litwindows/hc2343-yl4445"
HOUSES = ("hc2343", "yl4445")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("listen", "knock", "check"))
    args = parser.parse_args()
    cfg = json.loads(CONFIG.read_text())
    house = cfg["house"]
    if house not in HOUSES:
        raise SystemExit(f"Unknown house ID: {house}")
    peer = next(name for name in HOUSES if name != house)
    listening = args.action == "listen"
    client_id = f"litwindows-{house}-listener" if listening else f"litwindows-{uuid.uuid4().hex[:12]}"
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    client.username_pw_set(cfg["username"], cfg["password"])
    ready = threading.Event()

    def connected(client, userdata, flags, reason, properties):
        if reason.is_failure:
            print(f"Broker rejected connection: {reason}", flush=True)
            return
        if listening:
            client.subscribe([(f"{ROOT}/{house}/knock", 1), (f"{ROOT}/{house}/check", 1)])
        else:
            ready.set()

    def subscribed(client, userdata, mid, reasons, properties):
        if any(reason.is_failure for reason in reasons):
            print(f"Subscription rejected: {reasons}", flush=True)
            return
        print(f"Listening for {house}", flush=True)

    def received(client, userdata, message):
        if not message.retain:
            print(f"{message.topic}: {message.payload[:512].decode(errors='replace')!r}", flush=True)

    client.on_connect = connected
    client.on_subscribe = subscribed
    client.on_message = received
    client.connect("farlab.infosci.cornell.edu", 1883, keepalive=45)
    if listening:
        client.loop_forever()
        return

    client.loop_start()
    try:
        if not ready.wait(10):
            raise SystemExit("MQTT login timed out. Check the broker and credentials.")
        target = peer if args.action == "knock" else house
        topic = f"{ROOT}/{target}/{args.action}"
        payload = json.dumps({"from": house, "id": uuid.uuid4().hex,
                              "time": datetime.now(timezone.utc).isoformat()})
        receipt = client.publish(topic, payload, qos=1, retain=False)
        receipt.wait_for_publish(timeout=10)
        if not receipt.is_published():
            raise SystemExit("The broker did not acknowledge the message.")
        print(f"Broker acknowledged {topic}: {payload}")
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
