"""Collects what worked and what did not."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

OK, WARN, FAIL, SKIP, TODO = "ok", "warn", "fail", "skip", "todo"
COLORS = {OK: "32", WARN: "33", FAIL: "31", SKIP: "90", TODO: "36"}


@dataclass
class Entry:
    step: str
    status: str
    text: str
    hint: str = ""


class Report:
    def __init__(self, binding: str, openhab: str = "", quiet: bool = False) -> None:
        self.binding, self.openhab, self.quiet = binding, openhab, quiet
        self.entries: list[Entry] = []
        self.step = ""
        self.color = sys.stdout.isatty() and "NO_COLOR" not in os.environ

    def begin(self, step: str) -> None:
        self.step = step
        self._print(f"\n{step}")

    def add(self, status: str, text: str, hint: str = "") -> bool:
        self.entries.append(Entry(self.step, status, text, hint))
        tag = f"[{status.upper():^4}]"
        if self.color:
            tag = f"\033[{COLORS[status]}m{tag}\033[0m"
        self._print(f"  {tag} {text}")
        if hint:
            self._print(f"         {hint}")
        return status == OK

    def check(self, passed: bool, text: str, hint: str = "", otherwise: str = FAIL) -> bool:
        return self.add(OK if passed else otherwise, text, "" if passed else hint)

    def _print(self, text: str) -> None:
        if not self.quiet:
            print(text, flush=True)

    @property
    def counts(self) -> Counter:
        return Counter(e.status for e in self.entries)

    @property
    def failed(self) -> bool:
        return self.counts[FAIL] > 0

    def summary(self) -> str:
        c = self.counts
        return (f"{c[OK]} ok, {c[WARN]} warnings, {c[FAIL]} failed, "
                f"{c[TODO]} to do, {c[SKIP]} skipped")

    def save(self, folder: Path) -> Path:
        """Writes report.json for programs and report.md for people."""
        folder.mkdir(parents=True, exist_ok=True)
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        data = {"binding": self.binding, "openhab": self.openhab, "time": now,
                "summary": dict(self.counts), "entries": [asdict(e) for e in self.entries]}
        (folder / "report.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        lines = [f"# Setup report: {self.binding}", "", f"openHAB {self.openhab}, {now}", "",
                 f"Result: {self.summary()}"]
        step = None
        for e in self.entries:
            if e.step != step:
                step = e.step
                lines += ["", f"## {step}", ""]
            lines.append(f"- **{e.status.upper()}** {e.text}" + (f" ({e.hint})" if e.hint else ""))
        path = folder / "report.md"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path
