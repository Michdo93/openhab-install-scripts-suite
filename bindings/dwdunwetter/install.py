"""DWD Unwetter: weather warnings for a municipality in Germany."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class DwdUnwetterInstaller(BindingInstaller):
    binding = "dwdunwetter"
    title = "DWD Unwetter"
    docs = "https://www.openhab.org/addons/bindings/dwdunwetter/"
    tested = "configuration"
    questions = (
        Question("cell_id", "Warning cell ID of the municipality, for example 808327002"),)

    def manual_things(self):
        yield ThingSpec("dwdunwetter:dwdwarnings:home", "Unwetterwarnung", config={
            "cellId": str(self.answers["cell_id"]),
            "warningCount": int(self.setting("warnings", 1))})
