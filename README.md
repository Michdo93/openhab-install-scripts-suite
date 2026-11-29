# openhab-install-scripts-suite

A community collection of Python examples that help technicians set up openHAB bindings, prepare configuration, and verify the results. Each binding has its own directory. This is a learning and community project: a binding example can explain its specific requirements instead of promising universal, fully automated setup.

## Getting started

Prerequisite: openHAB is already installed and configured, and its REST API is reachable. Use either an API token or Basic Authentication (Basic Authentication must be explicitly enabled in openHAB).

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
Copy-Item .env.example .env
```

Edit `.env` and enter the complete base URL, including the scheme and, if needed, the port or proxy path, for example `https://openhab.example.net:8443`. Set either `OPENHAB_TOKEN` or both `OPENHAB_USERNAME` and `OPENHAB_PASSWORD`. Git ignores `.env`. For a private HTTPS certificate, set `OPENHAB_VERIFY` to a CA bundle path. Certificate verification should remain enabled.

```powershell
oh-suite hue
oh-suite sonos
oh-suite astro
oh-suite samsungtv
```

The scripts check the add-on list, install the binding if needed, start a discovery scan, list Inbox discoveries and existing channels, and check the available state. Example files are written to `generated/<binding>/` using the binding names `hue.things`, `hue.items`, `hue.sitemap`, or `sonos.*`. Review the comments and example UIDs/channels against your own installation before copying files to `conf/things`, `conf/items`, and `conf/sitemaps`. The REST API does not automatically install text files placed in these directories as openHAB files. `generated/` is intentionally local and is not committed.

The suite also includes generic setup examples for Amazon Echo Control, Astro, deCONZ, digitalSTROM, Doorbird, DWD Pollenflug, DWD Unwetter, Home Assistant, Homematic, Kodi, Miele Cloud, Neato, Netatmo, OpenWeatherMap, Samsung TV, Somfy TaHoma, Sony PlayStation, and Systeminfo. Tankerkönig is included for installations that still support its openHAB 5.1 binding. These examples install the add-on when needed, inspect discovery and configured Things, and create setup notes. They do not invent device configuration or channel IDs: follow the binding-specific notes and use the observed Thing channels before deploying Items. See [the binding example guide](docs/binding-examples.md).

At the end, a verification report is printed to the console and saved as `setup-report.json`. The report distinguishes missing entries from reachable Things. Failures are expected and useful when the required hardware is unavailable or discovery has not yet been confirmed.

## What the examples show

### Hue

The Hue Bridge is discovered through mDNS. After adding it, press the physical button on the Bridge; the binding adds devices to the Inbox only after authorization. The script waits for Inbox entries and lists channels for Hue Things that have already been added. Then use the actual `thingUID`s, resource IDs, and channel IDs from your installation. The example does not send a command to a light.

### Sonos

The script lists Inbox discoveries and asks before adding each one. A Sonos Thing requires the player's UDN. Channel IDs depend on the Thing UID and device. The example lists the channels actually present and shows the player, volume, and mute controls as Items; it does not send playback commands.

## Project layout

```text
bindings/<binding>/install.py   Entry point and binding-specific steps
src/openhab_install_scripts_suite/ Shared configuration, REST helpers, and verification report
templates/                      Jinja 3 templates for Things, Items, and sitemap
docs/                           Contribution and extension guides
```

The shared workflow checks the binding status and installs it if needed; starts discovery where supported; displays Inbox and Thing information; reads channels; generates configuration examples; and finally checks Items, Things, and optional Rules with `openhab-test-suite`. An active switch or volume test can affect devices, so it belongs in a binding-specific example that must be explicitly enabled.

## Rules, transformations, and customer projects

Binding-specific transformations and Rules DSL, openHAB Python (GraalPy), or JavaScript (GraalJS) belong in clearly marked optional examples. Not every binding needs them. This starter project does not install these rules automatically. Companies can keep customer customizations in a separate private project and reuse templates and helpers from this suite.

## Contributing

Please read [docs/contributing.md](docs/contributing.md). A new contribution should state its discovery limitations, manual prerequisites, required configuration, and verifiable success criteria. The binding documentation is the source for specific channel and configuration details.

## License

MIT. See [LICENSE](LICENSE).
