"""The things a setup script talks about, independent of any file format."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ThingSpec:
    uid: str
    label: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    bridge_uid: str | None = None
    is_bridge: bool = False
    location: str = ""

    @property
    def id(self) -> str:
        return self.uid.rsplit(":", 1)[-1]

    @property
    def type_uid(self) -> str:
        return ":".join(self.uid.split(":")[:2])


@dataclass
class ItemSpec:
    type: str
    name: str
    label: str = ""
    icon: str = ""
    groups: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    channel: str = ""
    profile: dict[str, str] = field(default_factory=dict)
    #: UID of the Thing this Item belongs to (not written to the file)
    thing_uid: str = ""


@dataclass
class WidgetSpec:
    type: str
    item: str
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class RuleSpec:
    """A Rule that is rendered from bindings/<id>/rules/<template>.<language>.j2"""

    template: str
    name: str
    context: dict[str, Any] = field(default_factory=dict)


@dataclass
class ActiveTest:
    """Sends a command to a real device. Only runs with --test-commands."""

    item: str
    command: str
    expected: str | None = None
