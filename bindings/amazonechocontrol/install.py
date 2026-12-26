"""Amazon Echo Control: account first, devices after the login in the browser."""

from openhab_install_scripts_suite import BindingInstaller, ThingSpec


class AmazonEchoControlInstaller(BindingInstaller):
    binding = "amazonechocontrol"
    title = "Amazon Echo Control"
    docs = "https://www.openhab.org/addons/bindings/amazonechocontrol/"
    tested = "configuration"
    manual_steps = (
        "After the first run, log in to Amazon at <openHAB>/amazonechocontrol/account, "
        "then run this script again to add the Echo devices.",)
    channels = ("player", "volume", "title", "textToSpeech", "startCommand", "lastVoiceCommand")
    discovery_rounds = 2

    def manual_things(self):
        yield ThingSpec("amazonechocontrol:account:main", "Amazon account")
