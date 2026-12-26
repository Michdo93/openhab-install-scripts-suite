# openHAB Install Scripts Suite

Set up openHAB bindings with one command: install the binding, find the devices, write
`.things`, `.items` and `.sitemap` files, optionally add Rules, and check the result.

```text
$ oh-suite install sonos --rules js

=== Sonos ===

Add-ons
  [ OK ] binding-sonos installed

Things
  [ OK ] found Küche (sonos:One)
  [ OK ] sonos.things deployed
...
Verification
  [ OK ] Thing sonos:One:RINCON_... is ONLINE
  [ OK ] 10 Items exist with the right type
  [ OK ] 8 of 8 Items are linked to their channel
  [ OK ] Sitemap sonos shows 8 of 8 Items
  [ OK ] Rule 'Sonos: limit Sonos_Kueche_Volume' is ready
```

The suite is meant for technicians who set up openHAB for others, and for everybody who does
not want to type the same configuration twice. It is a community project: every binding has
its own small script, and most of them have fewer than 50 lines.

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-support-yellow)](https://buymeacoffee.com/Michdo93)

## Requirements

- openHAB 5.3 or later, installed and running (the suite uses `/rest/file-format/parse`)
- Python 3.11 or later
- An API token of an administrator, or Basic Authentication
- Write access to the openHAB configuration folder, if files should be installed directly

## Installation

```bash
git clone https://github.com/Michdo93/openhab-install-scripts-suite.git
cd openhab-install-scripts-suite
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
cp .env.example .env               # then edit .env
oh-suite doctor
```

Create the token in the Main UI (click your user name, then *Create new API token*). Run the
suite as a user that may write to the configuration folder. On openHABian and Debian that is a
member of the group `openhab`:

```bash
sudo usermod -aG openhab $USER     # log in again afterwards
```

If openHAB runs on another computer, mount its configuration folder (openHABian shares it with
Samba) or leave `OPENHAB_CONF` empty and copy the files from `generated/` yourself.

## Usage

| Command | Purpose |
| --- | --- |
| `oh-suite doctor` | Check connection, login and folders |
| `oh-suite list` | Show all binding scripts and how they were tested |
| `oh-suite info hue` | Show Thing types and parameters of an installed binding |
| `oh-suite install hue sonos` | Set up one or more bindings |
| `oh-suite remove hue` | Delete the files that the script created |
| `oh-suite new mybinding` | Create the skeleton of a new script |

Options of `install`:

| Option | Meaning |
| --- | --- |
| `--dry-run` | Only write to `generated/`, change nothing in openHAB |
| `--answers FILE` | Answers and settings from a TOML file, see `answers.example.toml` |
| `--rules dsl\|python\|js` | Also install the example Rules in this language |
| `--test-commands` | Also switch real devices and restore their state |
| `--yes` | Accept every discovered device without asking |
| `--force` | Overwrite files that were edited by hand (a backup is kept) |

The exit code is 0 if everything worked, 1 if a check failed and 2 if the suite could not start.
Every run writes `report.json` and `report.md` to `generated/<binding>/`.

### What happens to my own changes?

Every generated file starts with a checksum. If you edit the file, the suite notices and leaves
it alone. Things from an earlier run are read back from the file, so a second run only adds what
is new. Things that you created in the Main UI are never changed, but they get Items.

## Bindings

| Tested | Meaning | Bindings |
| --- | --- | --- |
| software | Complete run, no hardware needed | Astro, MQTT Discovery (`homeassistant`), Network, NTP, Systeminfo |
| simulator | Complete run against a simulated device | Philips Hue, Sonos |
| configuration | openHAB accepts the files, but no device was there | Amazon Echo Control, digitalSTROM, DoorBird, DWD Pollenflug, DWD Unwetter, Homematic, Kodi, Miele Cloud, Neato, Netatmo, OpenWeatherMap, Somfy TaHoma, Tankerkönig |
| untested | Only Thing types and channel IDs were checked | deCONZ, Samsung TV, Sony PlayStation |

You own one of these devices? A report from a real installation is the most valuable
contribution, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Limits

- Discovery only finds devices in the same network, and many need to be switched on.
- Cloud bindings need a login in the browser. The script says so, and a second run adds the
  devices.
- The Rules are examples. Read them before you rely on them.

## Development

```bash
pip install -e '.[dev,simulators]'
pytest                              # tests without openHAB
OPENHAB_URL=... OPENHAB_TOKEN=... pytest     # also checks all scripts against openHAB
python simulators/sonos_player.py   # a Sonos player without hardware
```

How to write a script is explained in [docs/writing-scripts.md](docs/writing-scripts.md).

## Related projects

- [python-openhab-rest-client](https://github.com/Michdo93/python-openhab-rest-client)
- [openhab-test-suite](https://github.com/Michdo93/openhab-test-suite)
- [Examples of the German book "openHAB Installationsskripte"](https://github.com/Michdo93/openHAB-Installationsskripte-Examples)

## License

MIT, see [LICENSE](LICENSE). openHAB is a project of the openHAB Foundation e.V. Product names
belong to their owners. The simulators are test tools and not affiliated with the manufacturers.
