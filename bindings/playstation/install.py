"""Sony PlayStation: consoles in standby."""

from openhab_install_scripts_suite import BindingInstaller, Question


class PlaystationInstaller(BindingInstaller):
    binding = "playstation"
    title = "Sony PlayStation"
    docs = "https://www.openhab.org/addons/bindings/playstation/"
    tested = "untested"
    manual_steps = (
        "Put the console into standby, otherwise it is not found.",
        "Get the user credential with PS4-Waker as described in the documentation.",)
    questions = (
        Question("credential", "User credential of the PS4", secret=True),
        Question("pairing_code", "Pairing code shown by the PS4 (empty if paired)", ""),
    )

    def thing_from_inbox(self, entry):
        thing = super().thing_from_inbox(entry)
        if entry["thingTypeUID"] == "playstation:PS4":
            thing.config["userCredential"] = self.answers["credential"]
            if self.answers["pairing_code"]:
                thing.config["pairingCode"] = str(self.answers["pairing_code"])
        return thing
