"""Turns labels and channel IDs into valid, readable names."""

from __future__ import annotations

import re
import unicodedata

UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue",
                         "ß": "ss"})


def words(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.translate(UMLAUTS))
    text = text.encode("ascii", "ignore").decode()
    return re.findall(r"[A-Za-z0-9]+", text)


def item_part(text: str) -> str:
    """'Stehlampe (Küche)' -> 'Stehlampe_Kueche'"""
    return "_".join(w[0].upper() + w[1:] for w in words(text))


def channel_part(channel_id: str) -> str:
    """'color-temperature' -> 'ColorTemperature', 'rise#start' -> 'RiseStart'"""
    return "".join(w[0].upper() + w[1:] for w in words(channel_id))


def thing_id(text: str) -> str:
    """An ID for a Thing that is not discovered, for example from its label."""
    return "-".join(w.lower() for w in words(text)) or "thing"


class NameRegistry:
    """Hands out every Item name only once."""

    def __init__(self) -> None:
        self.used: set[str] = set()

    def unique(self, *parts: str) -> str:
        name = "_".join(p for p in parts if p)
        if name[:1].isdigit():
            name = f"_{name}"
        candidate, number = name, 2
        while candidate in self.used:
            candidate, number = f"{name}_{number}", number + 1
        self.used.add(candidate)
        return candidate
