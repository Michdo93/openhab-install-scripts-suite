"""Renders openHAB files with Jinja and lets openHAB check them."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import requests
from jinja2 import ChoiceLoader, Environment, FileSystemLoader, StrictUndefined
from openhab import OpenHABClient

TEMPLATES = Path(__file__).with_name("templates")
MEDIA_TYPES = {"things": "text/vnd.openhab.dsl.thing", "items": "text/vnd.openhab.dsl.item",
               "sitemap": "text/vnd.openhab.dsl.sitemap",
               "rules": "application/vnd.openhab.dsl.rule"}


def quote(value: Any) -> str:
    """Writes a value the way openHAB expects it in a configuration file."""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if isinstance(value, (list, tuple)):
        return ", ".join(quote(v) for v in value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def environment(binding_dirs: Iterable[Path] = ()) -> Environment:
    """Templates in bindings/<id>/templates win over those of the suite."""
    folders = [d / name for d in binding_dirs for name in ("templates", "rules")]
    env = Environment(loader=ChoiceLoader([FileSystemLoader(f) for f in [*folders, TEMPLATES]]),
                      undefined=StrictUndefined, autoescape=False, trim_blocks=True,
                      lstrip_blocks=True, keep_trailing_newline=True)
    env.filters["q"] = quote
    return env


def parse(client: OpenHABClient, kind: str, text: str) -> dict[str, Any]:
    """Lets openHAB read a file without installing it. Raises ValueError if it cannot."""
    try:
        result = client.post("/file-format/parse", data=text,
                             headers={"Content-Type": MEDIA_TYPES[kind]})
    except requests.HTTPError as exc:
        if exc.response.status_code == 400:
            raise ValueError(exc.response.text.strip()) from exc
        raise
    return result if isinstance(result, dict) else {}
