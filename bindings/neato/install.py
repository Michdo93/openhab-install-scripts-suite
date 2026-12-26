"""Neato: vacuum cleaners through the cloud of the manufacturer."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class NeatoInstaller(BindingInstaller):
    binding = "neato"
    title = "Neato"
    docs = "https://www.openhab.org/addons/bindings/neato/"
    tested = "configuration"
    questions = (
        Question("email", "E-mail address of the Neato account"),
        Question("password", "Password", secret=True),
    )
    discovery_rounds = 2

    def manual_things(self):
        yield ThingSpec("neato:neatoaccount:main", "Neato account", config={
            "email": self.answers["email"], "password": self.answers["password"]})
