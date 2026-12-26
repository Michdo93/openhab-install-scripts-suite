"""Simulated MQTT device that announces itself with Home Assistant MQTT Discovery.

    python simulators/mqtt_device.py --host localhost

It publishes a temperature sensor, a switch and a dimmable light, and it reacts
to commands. Any MQTT broker will do.
"""
from __future__ import annotations

import argparse
import json
import random
import time

import paho.mqtt.client as mqtt

NODE = "sim_garden"
DEVICE = {"identifiers": [NODE], "name": "Gartenhaus", "manufacturer": "Simulator", "model": "SIM-1"}
AVAILABILITY = f"{NODE}/status"
ENTITIES = {
    ("sensor", "temperature"): {
        "name": "Temperatur", "state_topic": f"{NODE}/temperature", "unit_of_measurement": "°C",
        "device_class": "temperature", "state_class": "measurement"},
    ("switch", "pump"): {
        "name": "Pumpe", "state_topic": f"{NODE}/pump", "command_topic": f"{NODE}/pump/set"},
    ("light", "lamp"): {
        "name": "Lampe", "state_topic": f"{NODE}/lamp", "command_topic": f"{NODE}/lamp/set",
        "brightness_state_topic": f"{NODE}/lamp/brightness", "brightness_scale": 100,
        "brightness_command_topic": f"{NODE}/lamp/brightness/set"},
}


def on_connect(client, userdata, flags, reason, properties) -> None:
    for (component, object_id), config in ENTITIES.items():
        payload = {**config, "unique_id": f"{NODE}_{object_id}", "device": DEVICE,
                   "availability_topic": AVAILABILITY}
        client.publish(f"homeassistant/{component}/{NODE}/{object_id}/config",
                       json.dumps(payload, ensure_ascii=False), retain=True)
    client.subscribe(f"{NODE}/+/set")
    client.subscribe(f"{NODE}/+/+/set")
    client.publish(AVAILABILITY, "online", retain=True)
    for topic, value in (("pump", "OFF"), ("lamp", "OFF"), ("lamp/brightness", "60")):
        client.publish(f"{NODE}/{topic}", value, retain=True)
    print("[mqtt] device announced", flush=True)


def on_message(client, userdata, message) -> None:
    value = message.payload.decode()
    print(f"[mqtt] {message.topic} = {value}", flush=True)
    client.publish(message.topic.removesuffix("/set"), value, retain=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    args = parser.parse_args()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=NODE)
    client.on_connect, client.on_message = on_connect, on_message
    client.will_set(AVAILABILITY, "offline", retain=True)
    client.connect(args.host, args.port)
    client.loop_start()
    try:
        while True:
            client.publish(f"{NODE}/temperature", f"{random.uniform(4, 6):.1f}", retain=True)
            time.sleep(10)
    except KeyboardInterrupt:
        client.publish(AVAILABILITY, "offline", retain=True).wait_for_publish()


if __name__ == "__main__":
    main()
