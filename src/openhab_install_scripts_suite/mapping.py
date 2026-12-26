"""Rules for turning channels into Items and Items into sitemap widgets."""

from __future__ import annotations

from fnmatch import fnmatch
from typing import Any

from .model import ItemSpec, WidgetSpec

ICONS = {"Color": "colorlight", "Dimmer": "slider", "Rollershutter": "rollershutter",
         "Contact": "contact", "Player": "player", "DateTime": "time", "Switch": "switch"}


def select_channels(channels: list[dict], types: dict[str, dict],
                    patterns: tuple[str, ...]) -> list[dict]:
    """Keeps channels that can be linked and that are worth an Item.

    With patterns, only matching channel IDs are kept, in the order of the patterns.
    Without patterns, everything except "advanced" channels is kept.
    """
    usable = [c for c in channels if c.get("kind", "STATE") == "STATE" and c.get("itemType")]
    if patterns:
        ranked = [(next((i for i, p in enumerate(patterns) if fnmatch(c["id"], p)), None), c)
                  for c in usable]
        return [c for rank, c in sorted((r for r in ranked if r[0] is not None),
                                        key=lambda r: r[0])]
    return [c for c in usable if not types.get(c.get("channelTypeUID"), {}).get("advanced")]


def label_with_format(label: str, item_type: str, state: dict[str, Any]) -> str:
    """Adds a format only where the channel does not already define one."""
    if state.get("pattern") or item_type in ("Player", "Color", "Image", "Location"):
        return label
    if item_type == "Switch" and not state.get("readOnly"):
        return label
    if item_type.startswith("Number:"):
        return f"{label} [%.1f %unit%]"
    formats = {"Number": "%.1f", "Dimmer": "%d %%", "Rollershutter": "%d %%",
               "DateTime": "%1$td.%1$tm.%1$tY %1$tH:%1$tM"}
    return f"{label} [{formats.get(item_type, '%s')}]"


def icon_for(item_type: str, channel_type: dict) -> str:
    return (channel_type.get("category") or ICONS.get(item_type, "")).lower()


def widget_for(item: ItemSpec, state: dict[str, Any]) -> WidgetSpec:
    """Chooses the sitemap element that fits the Item type and the channel."""
    base = item.type.split(":")[0]
    options = [(o["value"], o.get("label") or o["value"]) for o in state.get("options") or []]
    if base == "Player":
        return WidgetSpec("Default", item.name)
    if base == "Image":
        return WidgetSpec("Image", item.name)
    if base == "Location":
        return WidgetSpec("Mapview", item.name, {"height": 5})
    if state.get("readOnly") or base in ("Contact", "DateTime", "Call"):
        return WidgetSpec("Text", item.name)
    if options:
        return WidgetSpec("Selection", item.name, {"mappings": options})
    if base in ("Switch", "Rollershutter"):
        return WidgetSpec("Switch", item.name)
    if base == "Dimmer":
        return WidgetSpec("Slider", item.name)
    if base == "Color":
        return WidgetSpec("Colorpicker", item.name)
    if base == "Number" and {"minimum", "maximum"} <= state.keys():
        low, high = state["minimum"], state["maximum"]
        step = state.get("step") or 1
        if (high - low) / step > 200:  # nobody presses a button 9000 times
            step = 10 ** (len(str(int(high - low))) - 2)
        return WidgetSpec("Setpoint", item.name, {"minValue": low, "maxValue": high,
                                                  "step": step})
    return WidgetSpec("Text", item.name)
