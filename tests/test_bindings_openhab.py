"""Checks every binding script against a running openHAB (the bindings get installed).

Runs only if OPENHAB_URL is set: OPENHAB_URL=... OPENHAB_TOKEN=... pytest -k openhab
"""
import os
from fnmatch import fnmatch

import pytest

from openhab_install_scripts_suite.config import Config
from openhab_install_scripts_suite.openhab_api import OpenHAB
from openhab_install_scripts_suite.registry import find_scripts, load_script

pytestmark = pytest.mark.skipif("OPENHAB_URL" not in os.environ, reason="needs openHAB")

#: Channels of these bindings exist only after a device was found.
DYNAMIC = {"hue", "homeassistant"}


@pytest.fixture(scope="module")
def api():
    return OpenHAB(Config.from_env().client())


@pytest.mark.parametrize("name", find_scripts())
def test_script_matches_binding(name, api):
    script = load_script(find_scripts()[name])
    for addon in (f"binding-{script.binding}", *script.addons):
        api.install(addon)
    types = {t["UID"].split(":")[1]: t["UID"] for t in api.types_of(script.binding)}
    for thing_type in script.thing_types:
        assert thing_type in types, f"unknown Thing type {thing_type}"
    if name in DYNAMIC:
        return
    known = set()
    for uid in types.values():
        data = api.thing_types.getThingType(uid)
        known |= {c["id"] for c in data.get("channels") or []}
        known |= {f"{g['id']}#{c['id']}" for g in data.get("channelGroups") or []
                  for c in g["channels"]}
    for pattern in script.channels:
        assert any(fnmatch(channel, pattern) for channel in known), f"unknown channel {pattern}"
