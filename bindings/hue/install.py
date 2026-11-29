"""Hue example: bridge discovery can require a physical button press."""
from __future__ import annotations

from openhab import Addons, Discovery, Inbox, Items, Things

from openhab_install_scripts_suite.common import discover, ensure_binding, generate_files, inspect_configured_things, run_checks, save_report, slug

BINDING = "hue"


def run(client) -> None:
    addons, discovery, inbox, things_api, items_api = Addons(client), Discovery(client), Inbox(client), Things(client), Items(client)
    ensure_binding(addons, BINDING)
    print("Hue note: approve the Bridge discovery result if prompted and press the button on the Bridge; devices are discovered only afterward.")
    found = discover(discovery, inbox, BINDING, wait_seconds=20)
    for result in found:
        print(f"  Inbox: {result.get('thingUID')} — {result.get('label', '')}")
    existing = things_api.getThings() or []
    hue_things = [thing for thing in existing if thing.get("UID", thing.get("uid", "")).startswith("hue:")]
    if hue_things:
        print("\nChannels of existing Hue Things:")
        inspect_configured_things(things_api, [t.get("UID", t.get("uid")) for t in hue_things])
    declarations = [f"// Thing {t.get('thingUID')} — authenticate in the openHAB UI first, then complete the file configuration." for t in found]
    if not declarations:
        declarations = ["// No discovery results: add the Bridge in the UI first and press its button."]
    item_specs = [
        {"type": "Switch", "name": "Hue_Example_Light", "label": "Hue example light", "icon": "light", "group": "Hue", "channel": "hue:device:bridge:resource:light"},
        {"type": "Dimmer", "name": "Hue_Example_Brightness", "label": "Hue brightness", "icon": "slider", "group": "Hue", "channel": "hue:device:bridge:resource:brightness"},
    ]
    output = generate_files(BINDING, declarations, item_specs, [{"type": "Switch", "item": "Hue_Example_Light", "label": "Hue light"}, {"type": "Slider", "item": "Hue_Example_Brightness", "label": "Brightness"}])
    configured_uids = [t.get("UID", t.get("uid", "")) for t in hue_things]
    print(f"\n[OK] Example files created: {output}")
    results = run_checks(client, configured_uids, [item["name"] for item in item_specs])
    print(f"Report: {save_report(BINDING, results)}")


if __name__ == "__main__":
    from openhab_install_scripts_suite.cli import main
    main()
