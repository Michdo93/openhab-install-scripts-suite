"""Simulated Philips Hue Bridge (CLIP API v2) for testing without hardware.

Implements what the openHAB Hue binding needs: mDNS announcement, link button,
/api registration, /clip/v2/resource over HTTP/2 and the event stream.

    sudo python simulators/hue_bridge.py --press-after 10
    curl -k -d '{"motion": true}' https://<ip>/sim/motion

Port 443 is required because the binding does not support any other port.
This is a test tool, not a Philips product, and it is not a full emulation.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import datetime
import ipaddress
import json
import secrets
import signal
import socket
import tempfile
import time
import uuid
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from hypercorn.asyncio import serve
from hypercorn.config import Config
from zeroconf import ServiceInfo
from zeroconf.asyncio import AsyncZeroconf

BRIDGE_ID = "001788fffe5e55ed"
NAMESPACE = uuid.UUID("6b1c0a1e-0000-4000-8000-000000000000")


def rid(name: str) -> str:
    """Stable resource id, so UIDs do not change between two runs."""
    return str(uuid.uuid5(NAMESPACE, name))


def ref(rtype: str, name: str) -> dict:
    return {"rid": rid(name), "rtype": rtype}


def build_resources() -> dict[str, list[dict]]:
    res: dict[str, list[dict]] = {}

    def add(rtype: str, name: str, **data) -> None:
        res.setdefault(rtype, []).append({"id": rid(name), "type": rtype, **data})

    def device(name: str, label: str, model: str, product: str, archetype: str, services: list[str]) -> None:
        add("device", name,
            product_data={"model_id": model, "manufacturer_name": "Simulator", "product_name": product,
                          "product_archetype": archetype, "certified": True, "software_version": "1.0.0"},
            metadata={"name": label, "archetype": archetype},
            services=[ref(s, f"{name}/{s}") for s in services])
        if "zigbee_connectivity" in services:
            add("zigbee_connectivity", f"{name}/zigbee_connectivity", owner=ref("device", name),
                status="connected", mac_address="00:17:88:01:00:00:00:01")

    def light(name: str, label: str, archetype: str, dimmable=True, color=False, ct=False) -> None:
        device(name, label, "SIM001", "Simulated light", archetype, ["light", "zigbee_connectivity"])
        data = {"owner": ref("device", name), "metadata": {"name": label, "archetype": archetype},
                "on": {"on": False}, "mode": "normal", "alert": {"action_values": ["breathe"]},
                "dynamics": {"status": "none", "status_values": ["none"], "speed": 0.0, "speed_valid": False}}
        if dimmable:
            data["dimming"] = {"brightness": 50.0, "min_dim_level": 2.0}
        if ct:
            data["color_temperature"] = {"mirek": 366, "mirek_valid": True,
                                         "mirek_schema": {"mirek_minimum": 153, "mirek_maximum": 500}}
        if color:
            data["color"] = {"xy": {"x": 0.4573, "y": 0.41}, "gamut_type": "C",
                             "gamut": {"red": {"x": 0.6915, "y": 0.3083}, "green": {"x": 0.17, "y": 0.7},
                                       "blue": {"x": 0.1532, "y": 0.0475}}}
        add("light", f"{name}/light", **data)

    add("bridge", "bridge/bridge", owner=ref("device", "bridge"), bridge_id=BRIDGE_ID,
        time_zone={"time_zone": "Europe/Berlin"})
    device("bridge", "Hue Bridge", "BSB002", "Hue Bridge", "bridge_v2", ["bridge"])
    light("ceiling", "Wohnzimmer Decke", "ceiling_round", color=True, ct=True)
    light("floor", "Stehlampe", "floor_shade", ct=True)
    light("plug", "Steckdose Regal", "plug", dimmable=False)

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    device("motion", "Bewegungsmelder Flur", "SML001", "Hue motion sensor", "unknown_archetype",
           ["motion", "temperature", "light_level", "device_power", "zigbee_connectivity"])
    owner = ref("device", "motion")
    add("motion", "motion/motion", owner=owner, enabled=True,
        motion={"motion": False, "motion_valid": True, "motion_report": {"changed": now, "motion": False}},
        sensitivity={"status": "set", "sensitivity": 2, "sensitivity_max": 4})
    add("temperature", "motion/temperature", owner=owner, enabled=True,
        temperature={"temperature": 20.5, "temperature_valid": True,
                     "temperature_report": {"changed": now, "temperature": 20.5}})
    add("light_level", "motion/light_level", owner=owner, enabled=True,
        light={"light_level": 12000, "light_level_valid": True,
               "light_level_report": {"changed": now, "light_level": 12000}})
    add("device_power", "motion/device_power", owner=owner,
        power_state={"battery_state": "normal", "battery_level": 87})

    add("room", "living", metadata={"name": "Wohnzimmer", "archetype": "living_room"},
        children=[ref("device", n) for n in ("ceiling", "floor", "plug")],
        services=[ref("grouped_light", "living/grouped_light")])
    add("grouped_light", "living/grouped_light", owner=ref("room", "living"), on={"on": False},
        dimming={"brightness": 50.0}, alert={"action_values": ["breathe"]})
    add("bridge_home", "home", children=[ref("room", "living"), ref("device", "motion")],
        services=[ref("grouped_light", "home/grouped_light")])
    add("grouped_light", "home/grouped_light", owner=ref("bridge_home", "home"), on={"on": False},
        dimming={"brightness": 50.0}, alert={"action_values": ["breathe"]})
    return res


class Bridge:
    def __init__(self, press_after: float | None, window: float) -> None:
        self.resources = build_resources()
        self.keys: set[str] = set()
        self.started = time.monotonic()
        self.press_after, self.window = press_after, window
        self.listeners: set[asyncio.Queue] = set()
        self.config = {"name": "Hue Bridge (Simulator)", "bridgeid": BRIDGE_ID.upper(), "modelid": "BSB002",
                       "mac": "00:17:88:5e:55:ed", "swversion": "1967054020", "apiversion": "1.67.0",
                       "datastoreversion": "172", "factorynew": False, "replacesbridgeid": None, "starterkitid": ""}

    def link_button_active(self) -> bool:
        if self.press_after is None:
            return False
        elapsed = time.monotonic() - self.started
        return self.press_after <= elapsed <= self.press_after + self.window

    # ---- HTTP -------------------------------------------------------
    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                await send({"type": message["type"] + ".complete"})
                if message["type"] == "lifespan.shutdown":
                    return
        body = b""
        while True:
            message = await receive()
            body += message.get("body", b"")
            if not message.get("more_body"):
                break
        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        method, path = scope["method"], scope["path"].rstrip("/")
        if path.startswith("/eventstream"):
            return await self.events(headers, send)
        status, data = self.route(method, path, headers, body)
        payload = json.dumps(data).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(payload)).encode())]})
        await send({"type": "http.response.body", "body": payload})

    def route(self, method: str, path: str, headers: dict, body: bytes) -> tuple[int, object]:
        if path == "/api" and method == "POST":
            if not self.link_button_active():
                return 200, [{"error": {"type": 101, "address": "", "description": "link button not pressed"}}]
            key = secrets.token_urlsafe(30)
            self.keys.add(key)
            print("[hue] application key created", flush=True)
            return 200, [{"success": {"username": key, "clientkey": secrets.token_hex(16).upper()}}]
        if path.startswith("/api/"):
            return 200, self.config
        if path == "/sim/motion" and method == "POST":  # not part of the real API
            state = {"motion": json.loads(body)["motion"], "motion_valid": True}
            state["motion_report"] = {"motion": state["motion"], "changed": datetime.datetime.now(
                datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}
            sensor = self.resources["motion"][0]
            sensor["motion"] = state
            self.publish({"id": sensor["id"], "type": "motion", "owner": sensor["owner"], "motion": state})
            return 200, {}
        if headers.get("hue-application-key") not in self.keys:
            return 403, {"errors": [{"description": "unauthorized"}], "data": []}
        parts = path.split("/")  # ['', 'clip', 'v2', 'resource', type, id]
        if parts[1:4] != ["clip", "v2", "resource"]:
            return 404, {"errors": [{"description": "Not Found"}], "data": []}
        rtype = parts[4] if len(parts) > 4 else None
        items = [r for t, rs in self.resources.items() if rtype in (None, t) for r in rs]
        if len(parts) > 5:
            items = [r for r in items if r["id"] == parts[5]]
            if not items:
                return 404, {"errors": [{"description": "Not Found"}], "data": []}
        if method == "PUT":
            change = json.loads(body)
            self.apply(items[0], change)
            return 200, {"errors": [], "data": [{"rid": items[0]["id"], "rtype": rtype}]}
        return 200, {"errors": [], "data": copy.deepcopy(items)}

    def apply(self, resource: dict, change: dict) -> None:
        print(f"[hue] PUT {resource['type']} {json.dumps(change)}", flush=True)
        targets = [resource]
        if resource["type"] == "grouped_light":
            targets += self.resources["light"]
        for target in targets:
            event = {"id": target["id"], "type": target["type"], "owner": target.get("owner")}
            for key, value in change.items():
                if key in target and isinstance(value, dict):
                    target[key].update(value)
                    event[key] = value
            self.publish(event)

    def publish(self, data: dict) -> None:
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        event = [{"creationtime": now, "id": str(uuid.uuid4()), "type": "update", "data": [data]}]
        for queue in self.listeners:
            queue.put_nowait(event)

    async def events(self, headers: dict, send) -> None:
        if headers.get("hue-application-key") not in self.keys:
            await send({"type": "http.response.start", "status": 403, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            return
        queue: asyncio.Queue = asyncio.Queue()
        self.listeners.add(queue)
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/event-stream")]})
        await send({"type": "http.response.body", "body": b": hi\n\n", "more_body": True})
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20)
                    data = f"id: {int(time.time())}:0\ndata: {json.dumps(event)}\n\n".encode()
                except asyncio.TimeoutError:
                    data = b": keepalive\n\n"
                await send({"type": "http.response.body", "body": data, "more_body": True})
        finally:
            self.listeners.discard(queue)


def certificate(ip: str, folder: Path) -> tuple[Path, Path]:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, BRIDGE_ID)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]), critical=False)
            .sign(key, hashes.SHA256()))
    cert_file, key_file = folder / "cert.pem", folder / "key.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()))
    return cert_file, key_file


def own_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("239.255.255.250", 1900))
        return s.getsockname()[0]


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ip", default=None, help="IP address to announce (default: detected)")
    parser.add_argument("--press-after", type=float, default=None, metavar="SECONDS",
                        help="press the link button after this many seconds (default: never)")
    parser.add_argument("--link-window", type=float, default=30, metavar="SECONDS",
                        help="how long the link button stays active (default: 30)")
    parser.add_argument("--key", action="append", default=[], help="application key that is already known")
    args = parser.parse_args()
    ip = args.ip or own_ip()
    bridge = Bridge(args.press_after, args.link_window)
    bridge.keys.update(args.key)
    with tempfile.TemporaryDirectory() as tmp:
        cert, key = certificate(ip, Path(tmp))
        config = Config()
        config.bind = [f"{ip}:443"]
        config.certfile, config.keyfile = str(cert), str(key)
        config.alpn_protocols = ["h2", "http/1.1"]
        info = ServiceInfo("_hue._tcp.local.", f"Hue Bridge - {BRIDGE_ID[-6:].upper()}._hue._tcp.local.",
                           addresses=[socket.inet_aton(ip)], port=443, server=f"{BRIDGE_ID}.local.",
                           properties={"bridgeid": BRIDGE_ID, "modelid": "BSB002"})
        zc = AsyncZeroconf(interfaces=[ip])
        await zc.async_register_service(info)
        print(f"[hue] simulated bridge {BRIDGE_ID} at https://{ip}", flush=True)
        try:
            stopped = asyncio.Event()  # say goodbye on mDNS when the simulator ends
            for number in (signal.SIGTERM, signal.SIGINT):
                asyncio.get_running_loop().add_signal_handler(number, stopped.set)
            await serve(bridge, config, shutdown_trigger=stopped.wait)
        finally:
            await zc.async_unregister_all_services()
            await zc.async_close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
