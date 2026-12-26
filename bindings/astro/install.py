"""Astro: sun and moon, calculated from the location of the house."""

from openhab import Services

from openhab_install_scripts_suite import BindingInstaller, ItemSpec, RuleSpec
from openhab_install_scripts_suite.config import SetupError


class AstroInstaller(BindingInstaller):
    binding = "astro"
    title = "Astro"
    docs = "https://www.openhab.org/addons/bindings/astro/"
    tested = "software"
    channels = ("rise#start", "set#start", "position#azimuth", "position#elevation",
                "phase#name", "season#name")

    def prepare(self):
        region = Services(self.client).getServiceConfig("org.openhab.i18n")
        if not region.get("location"):
            raise SetupError("Set the location of the house in Settings > Regional Settings, "
                             "otherwise Astro discovers nothing.")

    def extra_items(self):
        yield ItemSpec("Switch", "Astro_Dark", "Dark", icon="moon", groups=["Astro"],
                       tags=["Status"])

    def rules(self):
        for item in self.find_items("position#elevation"):
            if ":sun:" in item.channel:
                yield RuleSpec("dark", "Astro: is it dark?", {
                    "elevation": item.name, "dark": "Astro_Dark",
                    "limit": self.setting("dark_below", -6)})
