"""Netatmo: account first, devices after the login in the browser."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class NetatmoInstaller(BindingInstaller):
    binding = "netatmo"
    title = "Netatmo"
    docs = "https://www.openhab.org/addons/bindings/netatmo/"
    tested = "configuration"
    manual_steps = (
        "Create an app at https://dev.netatmo.com to get a client ID and a secret.",
        "After the first run, grant access at <openHAB>/netatmo/connect/account, then run "
        "this script again to add the devices.",)
    questions = (
        Question("client_id", "Client ID of the app"),
        Question("client_secret", "Client secret of the app", secret=True),
    )
    discovery_rounds = 2

    def manual_things(self):
        yield ThingSpec("netatmo:account:account", "Netatmo account", config={
            "clientId": self.answers["client_id"],
            "clientSecret": self.answers["client_secret"]})
