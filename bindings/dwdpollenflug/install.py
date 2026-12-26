"""DWD Pollenflug: pollen forecast for a region in Germany."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class DwdPollenflugInstaller(BindingInstaller):
    binding = "dwdpollenflug"
    title = "DWD Pollenflug"
    docs = "https://www.openhab.org/addons/bindings/dwdpollenflug/"
    tested = "configuration"
    questions = (
        Question("region", "Region ID of the DWD (112 is Hohenlohe/Oberschwaben)"),)

    def manual_things(self):
        yield ThingSpec("dwdpollenflug:bridge:dwd", "Deutscher Wetterdienst")
        region = int(self.answers["region"])
        yield ThingSpec(f"dwdpollenflug:region:dwd:{region}", "Pollenflug",
                        config={"regionID": region}, bridge_uid="dwdpollenflug:bridge:dwd")
