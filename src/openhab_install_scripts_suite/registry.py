"""Finds binding scripts in the suite and in private folders."""

from __future__ import annotations

import importlib.util
import inspect
import sys
from pathlib import Path

from .config import SetupError
from .installer import BindingInstaller

_REPO = Path(__file__).resolve().parents[2] / "bindings"
SUITE_BINDINGS = _REPO if _REPO.is_dir() else Path(__file__).with_name("bindings")


def find_scripts(extra: tuple[Path, ...] = ()) -> dict[str, Path]:
    """Private folders come first, so they can replace a script of the suite."""
    scripts: dict[str, Path] = {}
    for folder in (*extra, SUITE_BINDINGS):
        for path in sorted(folder.glob("*/install.py")):
            scripts.setdefault(path.parent.name, path)
    return dict(sorted(scripts.items()))


def load_script(path: Path) -> type[BindingInstaller]:
    """Imports install.py and returns the installer class that is defined in it."""
    name = f"oh_suite_{path.parent.name}_{abs(hash(path))}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    classes = [c for _, c in inspect.getmembers(module, inspect.isclass)
               if issubclass(c, BindingInstaller) and c.__module__ == name]
    if len(classes) != 1:
        raise SetupError(f"{path} must define exactly one BindingInstaller.")
    return classes[0]


def load_binding(name: str, extra: tuple[Path, ...] = ()) -> type[BindingInstaller]:
    scripts = find_scripts(extra)
    if name not in scripts:
        raise SetupError(f"There is no script for '{name}'. 'oh-suite list' shows all.")
    return load_script(scripts[name])
