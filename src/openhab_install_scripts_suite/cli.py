"""Command line: oh-suite <command>"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

import requests

from . import __version__
from .config import Config, SetupError
from .deploy import FOLDERS
from .installer import LANGUAGES, Options
from .openhab_api import OpenHAB, checked, wait_for
from .registry import find_scripts, load_binding, load_script
from .report import OK, SKIP, WARN, Report
from .scaffold import create_script

COMMANDS = ("list", "doctor", "info", "install", "remove", "new")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="oh-suite", description="Install scripts for openHAB")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="show all binding scripts")
    sub.add_parser("doctor", help="check the connection and the settings")
    info = sub.add_parser("info", help="show the Thing types and parameters of a binding")
    info.add_argument("binding")
    install = sub.add_parser("install", help="set up one or more bindings")
    install.add_argument("bindings", nargs="+", metavar="binding")
    install.add_argument("--answers", type=Path, metavar="FILE", help="TOML file with answers")
    install.add_argument("--rules", choices=LANGUAGES, help="install example Rules as well")
    install.add_argument("--yes", action="store_true", help="add everything without asking")
    install.add_argument("--force", action="store_true", help="overwrite files edited by hand")
    install.add_argument("--dry-run", action="store_true", help="only generate the files")
    install.add_argument("--test-commands", action="store_true",
                         help="also switch real devices to test them")
    remove = sub.add_parser("remove", help="delete the files of a binding script")
    remove.add_argument("binding")
    remove.add_argument("--force", action="store_true", help="also delete edited files")
    remove.add_argument("--uninstall", action="store_true", help="also uninstall the binding")
    for command in (install, remove):
        command.add_argument("--output", type=Path, default=Path("generated"), metavar="DIR")
    new = sub.add_parser("new", help="create the skeleton of a binding script")
    new.add_argument("binding")
    new.add_argument("--dir", type=Path, default=Path("bindings"))
    return parser


def list_scripts(config: Config | None) -> int:
    for name, path in find_scripts(config.binding_dirs if config else ()).items():
        script = load_script(path)
        print(f"{name:20} {script.title:24} tested: {script.tested}")
    return 0


def doctor(config: Config) -> int:
    report = Report("doctor")
    report.begin(f"Connection to {config.url}")
    api = OpenHAB(config.client())
    level = api.start_level()
    report.add(OK, f"openHAB {api.version()} accepts the login")
    report.check(level == 100, f"Start level {level}", "openHAB is still starting", WARN)
    if api.client.url.startswith("http://") and "localhost" not in config.url:
        report.add(WARN, "The connection is not encrypted", "Prefer https:// outside a test")
    report.begin("Configuration folder")
    if config.conf_dir is None:
        report.add(SKIP, "OPENHAB_CONF is not set, files are only generated")
    else:
        for folder in dict.fromkeys(FOLDERS.values()):
            path = config.conf_dir / folder
            probe = path / ".oh-suite"
            try:
                path.mkdir(parents=True, exist_ok=True)
                probe.touch()
                probe.unlink()
                report.add(OK, f"{path} is writable")
            except OSError as exc:
                report.check(False, f"{path} is not writable", str(exc))
    return int(report.failed)


def info(config: Config, binding: str) -> int:
    api = OpenHAB(config.client())
    if not api.is_installed(f"binding-{binding}"):
        raise SetupError(f"Install the binding first, otherwise its Thing types are unknown: "
                         f"binding-{binding}")
    has_discovery = binding in api.discovery.getDiscoveryBindings()
    print(f"{binding}: discovery {'available' if has_discovery else 'not available'}")
    for thing_type in sorted(api.types_of(binding), key=lambda t: not t.get("bridge")):
        kind = "Bridge" if thing_type.get("bridge") else "Thing"
        bridges = ", ".join(thing_type.get("supportedBridgeTypeUIDs") or [])
        print(f"\n{kind} {thing_type['UID']}" + (f" (needs {bridges})" if bridges else ""))
        for name, p in api.parameters(thing_type["UID"]).items():
            required = "required" if p.get("required") else "optional"
            default = f", default {p['defaultValue']}" if p.get("defaultValue") else ""
            print(f"    {name:26} {p['type'].lower():8} {required}{default}")
    return 0


def install(config: Config, args: argparse.Namespace) -> int:
    answers = {}
    if args.answers:
        answers = tomllib.loads(args.answers.read_text(encoding="utf-8"))
    options = Options(args.output, answers, args.rules, args.yes, args.force, args.dry_run,
                      args.test_commands)
    scripts = [load_binding(name, config.binding_dirs) for name in args.bindings]
    client, failed = config.client(), False
    for script in scripts:
        print(f"\n=== {script.title or script.binding} ===")
        failed |= script(client, config, options).run().failed
    return int(failed)


def remove(config: Config, args: argparse.Namespace) -> int:
    installer = load_binding(args.binding, config.binding_dirs)(
        config.client(), config, Options(args.output, force=args.force))
    if config.conf_dir is None:
        raise SetupError("OPENHAB_CONF is not set, so nothing was installed from here.")
    report = installer.report
    uids = [t.uid for t in installer.previous_things()]
    report.begin("Files")
    for kind in ("sitemap", "rules", "py", "js", "items", "things", "map"):
        result = installer.deployer.remove(kind)
        if result == "kept":
            report.add(WARN, f"{args.binding}.{kind} was edited by hand and stays",
                       "Use --force to delete it")
        elif result == "removed":
            report.add(OK, f"{args.binding}.{kind} removed")
    # openHAB removes the Things with a delay. Wait, so that a new setup starts clean.
    wait_for(lambda: not any(installer.api.thing(uid) for uid in uids), 20)
    if args.uninstall:
        checked(installer.api.addons.uninstallAddon(f"binding-{args.binding}"))
        report.add(OK, f"binding-{args.binding} uninstalled")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in find_scripts():  # "oh-suite hue" as in version 0.1
        argv.insert(0, "install")
    args = build_parser().parse_args(argv)
    try:
        if args.command == "list":
            return list_scripts(None)
        config = Config.from_env()
        if args.command == "doctor":
            return doctor(config)
        if args.command == "info":
            return info(config, args.binding)
        if args.command == "install":
            return install(config, args)
        if args.command == "remove":
            return remove(config, args)
        return create_script(OpenHAB(config.client()), args.binding, args.dir)
    except SetupError as exc:
        print(f"Error: {exc}", file=sys.stderr)
    except requests.RequestException as exc:
        print(f"Error: openHAB request failed: {exc}", file=sys.stderr)
    except BrokenPipeError:  # for example "oh-suite list | head"
        sys.stderr.close()
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
