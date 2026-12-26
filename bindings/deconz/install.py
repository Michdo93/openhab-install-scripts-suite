"""deCONZ: Zigbee gateway from dresden elektronik (ConBee, RaspBee)."""

from openhab_install_scripts_suite import BindingInstaller


class DeconzInstaller(BindingInstaller):
    binding = "deconz"
    title = "deCONZ"
    docs = "https://www.openhab.org/addons/bindings/deconz/"
    tested = "untested"
    manual_steps = (
        "Open Phoscon > Gateway > Advanced and press 'Authenticate app' when the Bridge "
        "is added. The binding fetches its API key itself.",)
    discovery_rounds = 2

    def thing_from_inbox(self, entry):
        thing = super().thing_from_inbox(entry)
        if entry["thingTypeUID"] == "deconz:deconz" and self.setting("apikey"):
            thing.config["apikey"] = self.setting("apikey")
        return thing
