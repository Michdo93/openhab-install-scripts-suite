"""Small helpers on top of python-openhab-rest-client."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from openhab import (
    Addons,
    ChannelTypes,
    Discovery,
    Inbox,
    OpenHABClient,
    Systeminfo,
    Things,
    ThingTypes,
)

from .config import SetupError
from .model import ThingSpec


def wait_for(condition: Callable[[], Any], timeout: float, interval: float = 1.0) -> Any:
    """Calls condition until it returns something true. Returns the last result."""
    end = time.monotonic() + timeout
    while not (result := condition()) and time.monotonic() < end:
        time.sleep(interval)
    return result


def failed(result: Any) -> bool:
    """The client library reports many errors as {"error": "..."} instead of raising."""
    return isinstance(result, dict) and set(result) == {"error"}


def checked(result: Any) -> Any:
    if failed(result):
        raise SetupError(f"openHAB reports: {result['error']}")
    return result


class OpenHAB:
    def __init__(self, client: OpenHABClient) -> None:
        self.client = client
        self.addons, self.discovery = Addons(client), Discovery(client)
        self.inbox, self.things = Inbox(client), Things(client)
        self.thing_types, self.channel_types = ThingTypes(client), ChannelTypes(client)
        self._group_labels: dict[str, dict[str, str]] = {}

    def version(self) -> str:
        return self.client.get("/")["runtimeInfo"]["version"]

    def start_level(self) -> int:
        return Systeminfo(self.client).getSystemInfo()["systemInfo"]["startLevel"]

    # ---- add-ons ---------------------------------------------------------
    def is_installed(self, addon_uid: str) -> bool:
        return bool(self.addon(addon_uid).get("installed"))

    def addon(self, addon_uid: str) -> dict:
        data = self.addons.getAddon(addon_uid)
        if failed(data):
            raise SetupError(f"openHAB does not know the add-on {addon_uid}.")
        return data

    def install(self, addon_uid: str, timeout: float = 180) -> bool:
        """Returns False if it was installed already. Waits until it is usable."""
        if self.is_installed(addon_uid):
            return False
        checked(self.addons.installAddon(addon_uid))
        if not wait_for(lambda: self.is_installed(addon_uid), timeout):
            raise SetupError(f"{addon_uid} was not installed within {timeout:.0f} s. "
                             "Look for the reason in openhab.log.")
        kind, _, name = addon_uid.partition("-")
        if kind == "binding":
            wait_for(lambda: self.types_of(name), 30)
        return True

    def types_of(self, binding: str) -> list[dict]:
        return checked(self.thing_types.getThingTypes(binding))

    # ---- discovery -------------------------------------------------------
    def scan(self, binding: str) -> int | None:
        """Starts a scan. Returns its duration in seconds, or None without discovery."""
        if binding not in (self.discovery.getDiscoveryBindings() or []):
            return None
        return int(checked(self.discovery.startBindingScan(binding)) or 0)

    def inbox_of(self, binding: str) -> list[dict]:
        return [e for e in checked(self.inbox.getDiscoveredThings(includeIgnored=False))
                if e["thingUID"].startswith(f"{binding}:")]

    # ---- Things ------------------------------------------------------------
    def thing(self, uid: str) -> dict | None:
        data = self.things.getThing(uid)
        return None if failed(data) else data

    def things_of(self, binding: str) -> list[dict]:
        return [t for t in checked(self.things.getThings()) if t["UID"].startswith(f"{binding}:")]

    def settled(self, uid: str) -> bool:
        """True once the binding has decided about the status of a Thing."""
        status = ((self.thing(uid) or {}).get("statusInfo") or {}).get("status")
        return status in ("ONLINE", "OFFLINE") or status == "REMOVED"

    def has_channels(self, uid: str) -> bool:
        return bool((self.thing(uid) or {}).get("channels"))

    def thing_type(self, type_uid: str) -> dict:
        return checked(self.thing_types.getThingType(type_uid))

    def parameters(self, type_uid: str) -> dict[str, dict]:
        thing_type = self.thing_type(type_uid)
        return {p["name"]: p for p in thing_type.get("configParameters") or []}

    def is_bridge_type(self, type_uid: str) -> bool:
        return bool(self.thing_type(type_uid).get("bridge"))

    def group_labels(self, type_uid: str) -> dict[str, str]:
        """Labels of the channel groups, for example {"rise": "Sunrise"}."""
        if type_uid not in self._group_labels:
            groups = self.thing_type(type_uid).get("channelGroups") or []
            self._group_labels[type_uid] = {g["id"]: g["label"] for g in groups
                                            if g.get("label")}
        return self._group_labels[type_uid]

    def channel_types_of(self, binding: str) -> dict[str, dict]:
        types = checked(self.channel_types.getChannelTypes(prefixes=f"{binding},system"))
        return {t["UID"]: t for t in types}


def spec_from_json(data: dict[str, Any]) -> ThingSpec:
    """Converts a Thing from the REST API or from file-format/parse."""
    return ThingSpec(uid=data["UID"], label=data.get("label") or "",
                     config=dict(data.get("configuration") or {}),
                     bridge_uid=data.get("bridgeUID"), is_bridge=bool(data.get("isBridge")),
                     location=data.get("location") or "")
