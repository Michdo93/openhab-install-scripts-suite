# Contributing

Every tested device helps. There are three good ways to start:

- **Report a run.** You own a device from the list? Run the script and open an issue with
  `generated/<binding>/report.md`. Remove addresses, serial numbers and names first.
- **Improve a script.** Better channel selection, a missing manual step, a useful Rule.
- **Add a binding.** Start with `oh-suite new <binding>` and
  [docs/writing-scripts.md](docs/writing-scripts.md).

Are you maintaining a binding? A script in this suite doubles as an end-to-end test: it
installs your binding, creates a Thing, links every important channel and reports what works.

## Checklist for a pull request

- [ ] `pytest` passes, also with `OPENHAB_URL` set
- [ ] A second run reports `unchanged` for every file
- [ ] `oh-suite remove <binding>` leaves nothing behind
- [ ] Rules exist in all three languages, or there are none
- [ ] `tested` says honestly how you tested
- [ ] No token, password, address or serial number in the code or in the pull request

State the openHAB version, the device and its firmware.
