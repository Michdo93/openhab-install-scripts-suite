"""Miele Cloud: account first, appliances after the pairing in the browser."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class MieleCloudInstaller(BindingInstaller):
    binding = "mielecloud"
    title = "Miele Cloud"
    docs = "https://www.openhab.org/addons/bindings/mielecloud/"
    tested = "configuration"
    manual_steps = (
        "Request a client ID at https://www.miele.com/f/com/en/register_api.aspx.",
        "After the first run, pair the account at <openHAB>/mielecloud, then run this "
        "script again to add the appliances.",)
    questions = (Question("email", "E-mail address of the Miele account"),)
    discovery_rounds = 2

    def manual_things(self):
        yield ThingSpec("mielecloud:account:home", "Miele account",
                        config={"email": self.answers["email"]})
