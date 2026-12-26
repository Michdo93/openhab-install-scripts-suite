"""Somfy TaHoma: account first, then blinds, lights and sensors."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class SomfyTahomaInstaller(BindingInstaller):
    binding = "somfytahoma"
    title = "Somfy TaHoma"
    docs = "https://www.openhab.org/addons/bindings/somfytahoma/"
    tested = "configuration"
    questions = (
        Question("email", "E-mail address of the Somfy account"),
        Question("password", "Password", secret=True),
    )
    discovery_rounds = 2

    def manual_things(self):
        yield ThingSpec("somfytahoma:bridge:home", "Somfy TaHoma", config={
            "email": self.answers["email"], "password": self.answers["password"]})
