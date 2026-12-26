"""Sonos: finds all players in the network and creates one Thing for each."""

from openhab_install_scripts_suite import ActiveTest, BindingInstaller, RuleSpec


class SonosInstaller(BindingInstaller):
    binding = "sonos"
    title = "Sonos"
    docs = "https://www.openhab.org/addons/bindings/sonos/"
    tested = "simulator"
    settle_timeout = 90  # the binding looks for its players only once a minute
    channels = ("control", "volume", "mute", "state", "currenttitle", "currentartist",
                "shuffle", "repeat")

    def thing_from_inbox(self, entry):
        thing = super().thing_from_inbox(entry)
        # "Sonos One (Küche)" becomes "Küche": people think in rooms, not in models.
        thing.label = entry["properties"].get("identification") or thing.label
        thing.location = thing.label
        return thing

    def customize_item(self, item, channel):
        if channel["id"] == "state":
            item.profile = {"profile": "transform:MAP", "function": "sonos.map",
                            "sourceFormat": "%s"}
        return item

    def rules(self):
        for volume in self.find_items("volume"):
            yield RuleSpec("volume_limit", f"Sonos: limit {volume.name}", {
                "volume": volume.name, "limit": self.setting("max_volume", 40)})

    def active_tests(self):
        for item in self.find_items("mute"):
            yield ActiveTest(item.name, "ON")
        for item in self.find_items("volume"):
            yield ActiveTest(item.name, "15")
