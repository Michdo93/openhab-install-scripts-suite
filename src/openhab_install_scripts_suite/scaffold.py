"""Creates the skeleton of a new binding script from what openHAB knows."""

from __future__ import annotations

from pathlib import Path

from .config import SetupError
from .openhab_api import OpenHAB
from .render import environment


def create_script(api: OpenHAB, binding: str, folder: Path) -> int:
    path = folder / binding / "install.py"
    if path.exists():
        raise SetupError(f"{path} exists already.")
    addon = api.addon(f"binding-{binding}")
    if not addon.get("installed"):
        api.install(f"binding-{binding}")
    types = []
    for thing_type in api.types_of(binding):
        required = [p for p in api.parameters(thing_type["UID"]).values() if p.get("required")]
        types.append({"uid": thing_type["UID"], "bridge": bool(thing_type.get("bridge")),
                      "needs": thing_type.get("supportedBridgeTypeUIDs") or [],
                      "required": required})
    types.sort(key=lambda t: (not t["bridge"], t["uid"]))
    text = environment().get_template("install.py.j2").render(
        binding=binding, title=addon["label"].removesuffix(" Binding"), docs=addon["link"],
        class_name="".join(w.capitalize() for w in binding.split("-")) + "Installer",
        discovery=binding in api.discovery.getDiscoveryBindings(), types=types[:12],
        more=max(0, len(types) - 12))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"{path} created. Edit it, then run: oh-suite install {binding} --dry-run")
    return 0
