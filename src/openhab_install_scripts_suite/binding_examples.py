from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from openhab import Addons, Discovery, Inbox, Things

from .common import discover, ensure_binding, inspect_configured_things, run_checks, save_report

ROOT = Path(__file__).resolve().parents[2]

BINDINGS: dict[str, dict[str, str]] = {
    "amazonechocontrol": {"name": "Amazon Echo Control", "note": "Create the Amazon account Bridge, then complete account login at /amazonechocontrol in your openHAB instance. Echo devices are discovered after authorization.", "docs": "https://www.openhab.org/addons/bindings/amazonechocontrol/"},
    "astro": {"name": "Astro", "note": "Set the openHAB system location to discover the local Sun and Moon automatically. Things can also be configured with latitude and longitude.", "docs": "https://www.openhab.org/addons/bindings/astro/"},
    "deconz": {"name": "deCONZ", "note": "Add the deCONZ Bridge and authorize its API key in the deCONZ interface when prompted. The Bridge discovers supported devices.", "docs": "https://www.openhab.org/addons/bindings/deconz/"},
    "digitalstrom": {"name": "digitalSTROM", "note": "Add the digitalSTROM Server Bridge and configure its network address plus username/password or an application token. Devices are discovered through the Bridge.", "docs": "https://www.openhab.org/addons/bindings/digitalstrom/"},
    "doorbird": {"name": "Doorbird", "note": "Automatic discovery is not supported. Configure the device address and credentials as described in the binding documentation, then add its Thing manually.", "docs": "https://www.openhab.org/addons/bindings/doorbird/"},
    "dwdpollenflug": {"name": "DWD Pollenflug", "note": "The binding discovers a default Bridge. Add a region Thing manually with the DWD region or part-region ID for your location.", "docs": "https://www.openhab.org/addons/bindings/dwdpollenflug/"},
    "dwdunwetter": {"name": "DWD Unwetter", "note": "Add a warning Thing manually and set the DWD warning-cell ID for a German municipality. This binding does not cover locations outside Germany.", "docs": "https://www.openhab.org/addons/bindings/dwdunwetter/"},
    "homeassistant": {"name": "Home Assistant", "note": "This binding uses Home Assistant MQTT Discovery. Configure an MQTT Broker Bridge in openHAB and publish discovery topics under the configured prefix (homeassistant by default).", "docs": "https://www.openhab.org/addons/bindings/homeassistant/"},
    "homematic": {"name": "Homematic", "note": "Configure a supported CCU, RaspberryMatic, Homegear, or compatible gateway. Check the gateway firewall and callback ports in the binding documentation; the Homematic IP Access Point is not supported by this binding.", "docs": "https://www.openhab.org/addons/bindings/homematic/"},
    "kodi": {"name": "Kodi", "note": "Enable Kodi's JSON-RPC web server and configure its host, port, and credentials in the Kodi Thing. Create one Thing per Kodi instance.", "docs": "https://www.openhab.org/addons/bindings/kodi/"},
    "mielecloud": {"name": "Miele Cloud", "note": "Create a Miele cloud account and developer credentials, then pair the account through the binding configuration page at /mielecloud. Supported appliances are discovered after authorization.", "docs": "https://www.openhab.org/addons/bindings/mielecloud/"},
    "neato": {"name": "Neato", "note": "Configure the Neato account Bridge with your account credentials before running discovery. The binding uses Neato cloud services and polls device state.", "docs": "https://www.openhab.org/addons/bindings/neato/"},
    "netatmo": {"name": "Netatmo", "note": "Configure and authorize a Netatmo account using the binding's OAuth flow. Keep client credentials and account tokens private.", "docs": "https://www.openhab.org/addons/bindings/netatmo/"},
    "openweathermap": {"name": "OpenWeatherMap", "note": "Create an OpenWeatherMap API key and configure the account Bridge. Weather Things also require the location coordinates.", "docs": "https://www.openhab.org/addons/bindings/openweathermap/"},
    "samsungtv": {"name": "Samsung TV", "note": "The TV must be powered on for UPnP discovery. Accept the openHAB remote connection prompt on the TV; keep openHAB and the TV on a network that passes multicast traffic.", "docs": "https://www.openhab.org/addons/bindings/samsungtv/"},
    "somfytahoma": {"name": "Somfy TaHoma", "note": "Configure the TaHoma account Bridge and authorize the cloud connection. Discoverable devices depend on the account and gateway.", "docs": "https://www.openhab.org/addons/bindings/somfytahoma/"},
    "playstation": {"name": "Sony PlayStation", "note": "Discovery supports PS4 consoles in standby. Pairing requires a credential obtained with PS4-Waker and a one-time code shown by the console. PS3 discovery requires its network wake setting.", "docs": "https://www.openhab.org/addons/bindings/playstation/"},
    "systeminfo": {"name": "Systeminfo", "note": "This binding reports information about the operating system and hardware of the machine running openHAB. Add the local Systeminfo Thing through the UI or file configuration.", "docs": "https://www.openhab.org/addons/bindings/systeminfo/"},
    "tankerkoenig": {"name": "Tankerkönig", "note": "This integration is documented for openHAB 5.1. Configure the web-service Thing with an API key and add station Things with their Tankerkönig station IDs. Check compatibility with your openHAB version before use.", "docs": "https://v51.openhab.org/addons/bindings/tankerkoenig/"},
}


def run_binding_example(client: Any, binding_id: str) -> None:
    spec = BINDINGS[binding_id]
    addons, discovery, inbox, things_api = Addons(client), Discovery(client), Inbox(client), Things(client)
    ensure_binding(addons, binding_id)
    print(f"\n{spec['name']}: {spec['note']}")
    found = discover(discovery, inbox, binding_id, wait_seconds=10)
    for result in found:
        print(f"  Inbox: {result.get('thingUID')} — {result.get('label', '')}")

    things = things_api.getThings() or []
    thing_uids = []
    for thing in things:
        uid = thing.get("UID", thing.get("uid", "")) or ""
        if isinstance(uid, str) and uid.startswith(binding_id + ":"):
            thing_uids.append(uid)
    if thing_uids:
        print(f"\nChannels of configured {spec['name']} Things:")
        inspect_configured_things(things_api, thing_uids)
    else:
        print("No configured Things found. Follow the binding-specific setup notes before linking Items.")

    declarations = [
        f"// Discovered Thing: {thing.get('thingUID')} — configure from the observed Thing details before deployment."
        for thing in found
    ]
    if not declarations:
        declarations = [f"// Add and configure {spec['name']} Things using the binding documentation before deployment."]
    output = ROOT / "generated" / binding_id
    output.mkdir(parents=True, exist_ok=True)
    template_env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    (output / f"{binding_id}.things").write_text(
        template_env.get_template("things.j2").render(binding=binding_id, things=declarations),
        encoding="utf-8",
    )
    (output / "setup-notes.md").write_text(
        f"# {spec['name']} setup notes\n\n{spec['note']}\n\n"
        f"Official documentation: {spec['docs']}\n\n"
        "The generated .things file contains discovery notes only. Add concrete Thing configuration from your installation before deploying it. "
        "Channel IDs vary by Thing; use the channels reported by openHAB to create Items.\n",
        encoding="utf-8",
    )
    print(f"\n[OK] Example files and setup notes created: {output}")
    results = run_checks(client, thing_uids, [])
    print(f"Report: {save_report(binding_id, results)}")
