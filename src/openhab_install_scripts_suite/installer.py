"""The common procedure. A binding script only describes what is different."""

from __future__ import annotations

import getpass
import inspect
import os
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openhab import OpenHABClient

from . import deploy, mapping, naming, render
from .config import Config, SetupError
from .model import ActiveTest, ItemSpec, RuleSpec, ThingSpec, WidgetSpec
from .openhab_api import OpenHAB, spec_from_json, wait_for
from .report import FAIL, OK, SKIP, TODO, WARN, Report
from .verify import Verifier

LANGUAGES = {"dsl": ("rules", None), "python": ("py", "automation-pythonscripting"),
             "js": ("js", "automation-jsscripting")}


@dataclass
class Question:
    """Something that only the person in front of the installation knows."""

    name: str
    text: str
    default: Any = None
    secret: bool = False


@dataclass
class Options:
    output: Path = Path("generated")
    answers: dict[str, Any] | None = None
    rules: str | None = None
    yes: bool = False
    force: bool = False
    dry_run: bool = False
    test_commands: bool = False
    quiet: bool = False


class BindingInstaller:
    #: Binding ID as in the documentation, also the name of the generated files
    binding = ""
    title = ""
    #: First part of every Item name, the title if empty
    prefix = ""
    docs = ""
    #: How this script was tested, from strong to weak: "device" (real hardware),
    #: "software" (no hardware needed), "simulator", "configuration" (openHAB accepts
    #: the files, but no device was there) or "untested"
    tested = "untested"
    #: Further add-ons, for example ("transformation-map",)
    addons: tuple[str, ...] = ()
    questions: tuple[Question, ...] = ()
    #: Steps that no script can do, shown before anything is changed
    manual_steps: tuple[str, ...] = ()
    #: Thing types to accept from the Inbox (IDs without the binding), empty for all
    thing_types: tuple[str, ...] = ()
    #: Channel IDs to create Items for (wildcards allowed), empty for all but "advanced"
    channels: tuple[str, ...] = ()
    #: 2 if a Bridge has to be online before it can discover its devices
    discovery_rounds = 1
    #: Seconds to wait until a new Thing reports ONLINE or OFFLINE
    settle_timeout = 30

    def __init__(self, client: OpenHABClient, config: Config, options: Options) -> None:
        self.client, self.options, self.api = client, options, OpenHAB(client)
        self.title = self.title or self.binding
        # A private script can inherit from one of the suite: its own files come first.
        self.folders = [Path(inspect.getfile(c)).parent for c in type(self).__mro__
                        if issubclass(c, BindingInstaller) and c is not BindingInstaller]
        self.report = Report(self.binding, self.api.version(), options.quiet)
        conf = None if options.dry_run else config.conf_dir
        self.deployer = deploy.Deployer(self.binding, options.output, conf, options.force)
        self.answers: dict[str, Any] = {}
        self.things: list[ThingSpec] = []
        self.foreign: list[ThingSpec] = []
        self.items: list[ItemSpec] = []
        self.channel_types: dict[str, dict] = {}
        self._channels: dict[str, list[dict]] = {}
        self.active_rules: list[RuleSpec] = []

    # =====================================================================
    #  Hooks: what a binding script may override
    # =====================================================================
    def prepare(self) -> None:
        """Checks requirements. Raise SetupError if the setup cannot work."""

    def manual_things(self) -> Iterable[ThingSpec]:
        """Things that discovery cannot find, usually built from self.answers."""
        return ()

    def thing_from_inbox(self, entry: dict) -> ThingSpec | None:
        """Turns an Inbox entry into a Thing. Return None to leave it in the Inbox."""
        known = self.api.parameters(entry["thingTypeUID"])
        config = {k: v for k, v in (entry.get("properties") or {}).items()
                  if k in known and v not in ("", [], None)}
        return ThingSpec(uid=entry["thingUID"], label=entry.get("label") or "", config=config,
                         bridge_uid=entry.get("bridgeUID"))

    def extra_items(self) -> Iterable[ItemSpec]:
        """Items without a channel, for example for the results of Rules."""
        return ()

    def customize_item(self, item: ItemSpec, channel: dict) -> ItemSpec | None:
        """Last word on every Item. Return None to drop it."""
        return item

    def rules(self) -> Iterable[RuleSpec]:
        """Rules for the Items in self.items. Templates live in the rules folder."""
        return ()

    def active_tests(self) -> Iterable[ActiveTest]:
        """Commands for --test-commands. They switch real devices."""
        return ()

    # =====================================================================
    #  The procedure
    # =====================================================================
    def run(self) -> Report:
        steps = (self.step_addons, self.step_requirements, self.step_things,
                 self.step_transformations, self.step_items, self.step_sitemap, self.step_rules,
                 self.step_verify)
        try:
            for step in steps:
                step()
        except SetupError as exc:
            self.report.add(FAIL, str(exc))
        path = self.report.save(self.deployer.output)
        self.report._print(f"\n{self.report.summary()}\nReport: {path}")
        return self.report

    def step_addons(self) -> None:
        self.report.begin("Add-ons")
        for uid in (f"binding-{self.binding}", *self.addons):
            self.install_addon(uid)

    def install_addon(self, uid: str) -> None:
        if self.options.dry_run and not self.api.is_installed(uid):
            raise SetupError(f"{uid} is not installed, and --dry-run does not install it.")
        new = self.api.install(uid)
        self.report.add(OK if new else SKIP, f"{uid} {'installed' if new else 'is installed'}")

    def step_requirements(self) -> None:
        if self.manual_steps:
            self.report.begin("Requirements")
        for text in self.manual_steps:
            self.report.add(TODO, text)
        # A Thing file from an earlier run already contains the answers.
        self.things = self.previous_things()
        if not self.things:
            self.answers = {q.name: self.ask(q) for q in self.questions}
        self.prepare()

    # ---- Things ------------------------------------------------------------
    def step_things(self) -> None:
        self.report.begin("Things")
        known = {t.uid for t in self.things}
        if not known:
            self.things = list(self.manual_things())
            known = {t.uid for t in self.things}
        self.foreign = [spec_from_json(t) for t in self.api.things_of(self.binding)
                        if t["UID"] not in known]
        for thing in self.foreign:
            self.report.add(SKIP, f"{thing.uid} exists already and stays as it is")
        if self.things:
            self.write_things()
        for number in range(self.discovery_rounds):
            new = [t for t in self.discover() if t.uid not in {x.uid for x in self.things}]
            for thing in new:
                self.report.add(OK, f"found {thing.label or thing.id} ({thing.type_uid})")
            if not new:
                if number == 0 and not self.things and not self.foreign:
                    self.report.add(WARN, "Nothing was found and nothing is configured",
                                    f"See {self.docs}")
                break
            self.things += new
            self.write_things()
            if self.deployer.conf_dir is None:
                break

    def previous_things(self) -> list[ThingSpec]:
        """Reads the Things of an earlier run back from the file."""
        path = self.deployer.target("things")
        if path is None or not path.exists():
            return []
        parsed = render.parse(self.client, "things", path.read_text(encoding="utf-8"))
        return [spec_from_json(t) for t in parsed.get("things", [])]

    def discover(self) -> list[ThingSpec]:
        seconds = self.api.scan(self.binding)
        if seconds is None:  # some bindings announce devices without a scan
            seconds = 8
        entries: list[dict] = []

        def finished() -> bool:
            # Results arrive one after another: wait until their number is stable.
            nonlocal entries
            before, entries = len(entries), self.api.inbox_of(self.binding)
            return bool(entries) and len(entries) == before

        wait_for(finished, max(5, min(seconds, 60)), 2)
        result = []
        for entry in entries:
            if self.thing_types and entry["thingTypeUID"].split(":")[1] not in self.thing_types:
                continue
            if not self.confirm(f"Add {entry.get('label')} ({entry['thingUID']})?"):
                continue
            if thing := self.thing_from_inbox(entry):
                result.append(thing)
        return sorted(result, key=lambda t: (t.label.lower(), t.uid))

    def write_things(self) -> None:
        for thing in self.things:
            thing.is_bridge = thing.is_bridge or self.api.is_bridge_type(thing.type_uid)
        self.things.sort(key=lambda t: (t.bridge_uid is not None, not t.is_bridge))
        self.write("things", things=self.things)
        if self.deployer.conf_dir is None:
            return
        for thing in self.things:
            wait_for(lambda uid=thing.uid: self.api.settled(uid), self.settle_timeout)

    # ---- transformations -------------------------------------------------------
    def step_transformations(self) -> None:
        paths = [f / "transform" / f"{self.binding}.map" for f in self.folders]
        path = next((p for p in paths if p.exists()), None)
        if path is None:
            return
        self.report.begin("Transformations")
        self.install_addon("transformation-map")
        self.write_text("map", path.read_text(encoding="utf-8"))

    # ---- Items ---------------------------------------------------------------
    def step_items(self) -> None:
        self.report.begin("Items")
        if self.deployer.conf_dir:  # some channels appear only after ONLINE
            for thing in self.things:
                if not thing.is_bridge:
                    wait_for(lambda uid=thing.uid: self.api.has_channels(uid), 15)
        self.channel_types = self.api.channel_types_of(self.binding)
        names, things = naming.NameRegistry(), [*self.things, *self.foreign]
        root = names.unique(naming.item_part(self.prefix or self.title))
        self.items = [ItemSpec("Group", root, self.title)]
        for thing in things:
            channels = mapping.select_channels(self.thing_channels(thing.uid),
                                               self.channel_types, self.channels)
            if not channels:
                continue
            part = naming.item_part(thing.label or thing.id).removeprefix(f"{root}_")
            group = names.unique(root, part)
            tag = self.thing_data(thing).get("semanticEquipmentTag")
            members = []
            for channel in channels:
                item = self.build_item(names.unique(group, naming.channel_part(channel["id"])),
                                       group, thing, channel)
                if item := self.customize_item(item, channel):
                    members.append(item)
            if members:
                self.items += [ItemSpec("Group", group, thing.label or thing.id, groups=[root],
                                        tags=[tag] if tag else [], thing_uid=thing.uid), *members]
        if len(self.items) == 1:
            self.items = []
            self.report.add(WARN, "No channels are known yet, so there are no Items")
            return
        self.items += self.extra_items()
        self.write("items", items=self.items)

    def thing_data(self, thing: ThingSpec) -> dict:
        """Live data if the Thing exists, otherwise what the Thing type promises."""
        if data := self.api.thing(thing.uid):
            return data
        text = render.environment().get_template("things.j2").render(things=[thing])
        return render.parse(self.client, "things", text)["things"][0]

    def build_item(self, name: str, group: str, thing: ThingSpec, channel: dict) -> ItemSpec:
        channel_type = self.channel_types.get(channel.get("channelTypeUID"), {})
        label = channel.get("label") or channel["id"]
        if "#" in channel["id"]:  # "Start time" alone says nothing: add "Sunrise"
            group_id = channel["id"].split("#")[0]
            label = f"{self.api.group_labels(thing.type_uid).get(group_id, group_id)}: {label}"
        label = mapping.label_with_format(label, channel["itemType"], self.state_of(channel))
        return ItemSpec(type=channel["itemType"], name=name, label=label,
                        icon=mapping.icon_for(channel["itemType"], channel_type), groups=[group],
                        tags=list(channel.get("defaultTags") or []),
                        channel=f"{thing.uid}:{channel['id']}", thing_uid=thing.uid)

    def state_of(self, channel: dict) -> dict:
        channel_type = self.channel_types.get(channel.get("channelTypeUID"), {})
        return channel.get("stateDescription") or channel_type.get("stateDescription") or {}

    def find_items(self, channel_id: str) -> list[ItemSpec]:
        """All Items whose channel has this ID, for example for Rules."""
        return [i for i in self.items if i.channel.rsplit(":", 1)[-1] == channel_id]

    # ---- sitemap ---------------------------------------------------------------
    def step_sitemap(self) -> None:
        if not self.items:
            return
        self.report.begin("Sitemap")
        frames = [{"label": group.label, "widgets": [
                      self.widget(i) for i in self.items if group.name in i.groups]}
                  for group in self.items if group.type == "Group" and group.groups]
        if extra := [self.widget(i) for i in self.items if not i.channel and i.type != "Group"]:
            frames.append({"label": self.title, "widgets": extra})
        self.write("sitemap", name=self.binding, label=self.title, frames=frames)

    def thing_channels(self, uid: str) -> list[dict]:
        """The channels of a Thing, read once."""
        if uid not in self._channels:
            thing = next(t for t in [*self.things, *self.foreign] if t.uid == uid)
            self._channels[uid] = self.thing_data(thing).get("channels") or []
        return self._channels[uid]

    def widget(self, item: ItemSpec) -> WidgetSpec:
        channel_id = item.channel.rsplit(":", 1)[-1]
        channel = next((c for c in self.thing_channels(item.thing_uid)
                        if c["id"] == channel_id), {}) if item.channel else {}
        return mapping.widget_for(item, self.state_of(channel))

    # ---- rules -------------------------------------------------------------------
    def step_rules(self) -> None:
        self.active_rules = list(self.rules()) if self.items else []
        if not self.active_rules:
            return
        self.report.begin("Rules")
        language = self.options.rules or self.deployed_language()
        if language is None:
            names = ", ".join(r.name for r in self.active_rules)
            self.report.add(SKIP, f"Available: {names}", "Choose with --rules dsl|python|js")
            self.active_rules = []
            return
        kind, addon = LANGUAGES[language]
        for other, _ in LANGUAGES.values():  # the same Rule must not run twice
            if other != kind and (result := self.deployer.remove(other)) != "missing":
                self.report.add(OK if result == "removed" else WARN,
                                f"{self.binding}.{other} {result}")
        if addon:
            self.install_addon(addon)
        env = render.environment(self.folders)
        body = "\n".join(env.get_template(f"{r.template}.{kind}.j2").render(rule=r, **r.context)
                         for r in self.active_rules)
        self.write_text(kind, body)

    def deployed_language(self) -> str | None:
        """A repeated run keeps the language of the Rules that are installed."""
        for language, (kind, _) in LANGUAGES.items():
            if (path := self.deployer.target(kind)) and path.exists():
                return language
        return None

    # ---- verification ------------------------------------------------------------
    def step_verify(self) -> None:
        self.report.begin("Verification")
        if self.deployer.conf_dir is None:
            self.report.add(SKIP, "Nothing was installed, so there is nothing to verify",
                            f"The files are in {self.deployer.output}")
            return
        self.verify()

    def verify(self) -> None:
        verifier = Verifier(self.client, self.report)
        verifier.check_things([t.uid for t in [*self.things, *self.foreign]],
                              self.settle_timeout)
        if self.items:
            verifier.check_items(self.items)
            verifier.check_sitemap(self.binding, [i.name for i in self.items if i.channel])
        verifier.check_rules(self.active_rules)
        tests = list(self.active_tests()) if self.items else []
        if tests and self.options.test_commands:
            verifier.run_active_tests(tests)
        elif tests:
            self.report.add(SKIP, f"{len(tests)} active tests", "Run them with --test-commands")

    # =====================================================================
    #  Helpers
    # =====================================================================
    def write(self, kind: str, **context: Any) -> None:
        template = render.environment(self.folders).get_template(f"{kind}.j2")
        self.write_text(kind, template.render(**context))

    def write_text(self, kind: str, body: str) -> None:
        name = f"{self.binding}.{kind}"
        if kind in render.MEDIA_TYPES:
            try:
                render.parse(self.client, kind, body)
            except ValueError as exc:
                raise SetupError(f"openHAB cannot read the generated {name}: {exc}") from exc
        result = self.deployer.write(kind, body)
        if result == "kept":
            self.report.add(WARN, f"{name} was edited by hand and stays as it is",
                            f"Compare it with {self.deployer.output / name}, or use --force")
        else:
            self.report.add(OK, f"{name} {result}")

    def ask(self, question: Question) -> Any:
        """Answer from the answers file, the environment, the keyboard or the default."""
        given = (self.options.answers or {}).get(self.binding, {})
        if question.name in given:
            return given[question.name]
        variable = f"OH_{self.binding}_{question.name}".upper()
        if variable in os.environ:
            return os.environ[variable]
        if sys.stdin.isatty() and not self.options.yes:
            suffix = f" [{question.default}]" if question.default is not None else ""
            reader = getpass.getpass if question.secret else input
            if answer := reader(f"  {question.text}{suffix}: ").strip():
                return answer
        if question.default is not None:
            return question.default
        raise SetupError(f"Missing answer: {question.text}. Set '{question.name}' in the "
                         f"[{self.binding}] table of the answers file, or {variable}.")

    def setting(self, name: str, default: Any = None) -> Any:
        """Optional value from the answers file. Never asks."""
        return (self.options.answers or {}).get(self.binding, {}).get(name, default)

    def confirm(self, text: str) -> bool:
        if self.options.yes or not sys.stdin.isatty():
            return True
        return input(f"  {text} [Y/n] ").strip().lower() in ("", "y", "yes", "j", "ja")
