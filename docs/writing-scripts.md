# Writing a binding script

A script describes only what is special about a binding. The procedure is always the same and
lives in `BindingInstaller`:

1. install the binding and further add-ons
2. ask the questions and check the requirements
3. create Things from answers and from the Inbox
4. install transformations
5. create Items for the channels, then a sitemap
6. install Rules, if the user chose a language
7. verify everything

## Start

```bash
oh-suite new kodi          # creates bindings/kodi/install.py with all Thing types
oh-suite info kodi         # shows every parameter
oh-suite install kodi --dry-run
```

## Attributes

| Attribute | Meaning |
| --- | --- |
| `binding`, `title`, `docs` | ID, display name, link to the documentation |
| `prefix` | First part of the Item names, if the title is too long |
| `tested` | `device`, `software`, `simulator`, `configuration` or `untested` |
| `addons` | Further add-ons, for example `("binding-mqtt",)` |
| `questions` | What only the user knows: `Question(name, text, default, secret)` |
| `manual_steps` | What no script can do |
| `thing_types` | Accept only these types from the Inbox |
| `channels` | Channel IDs for Items, with wildcards. Empty: all except "advanced" |
| `discovery_rounds` | 2 if a Bridge must be online first, 0 to ignore the Inbox |
| `settle_timeout` | Seconds until a new Thing must have a status |

## Hooks

| Method | Purpose |
| --- | --- |
| `prepare()` | Check requirements, raise `SetupError` |
| `manual_things()` | Yield `ThingSpec` objects built from `self.answers` |
| `thing_from_inbox(entry)` | Change a discovered Thing, or return `None` to skip it |
| `customize_item(item, channel)` | Change an Item, or return `None` to drop it |
| `extra_items()` | Yield Items without a channel |
| `rules()` | Yield `RuleSpec` objects |
| `active_tests()` | Yield `ActiveTest` objects for `--test-commands` |

`self.setting(name, default)` reads optional values from the answers file and never asks.
`self.find_items(channel_id)` returns the Items of a channel.

## Files next to install.py

```text
bindings/sonos/
  install.py
  rules/volume_limit.rules.j2    Rules DSL
  rules/volume_limit.py.j2       Python (GraalPy)
  rules/volume_limit.js.j2       JavaScript (GraalJS)
  transform/sonos.map            optional MAP file
  templates/items.j2             optional, replaces a template of the suite
```

In templates, write texts with the filter `q`: `label={{ label | q }}` adds the quotes and
escapes special characters.

## Private scripts

Set `OH_SUITE_BINDINGS` to a folder with the same structure. Scripts there replace those of the
suite and can inherit from them with `load_script(SUITE_BINDINGS / "sonos" / "install.py")`.
