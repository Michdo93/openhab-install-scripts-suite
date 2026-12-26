"""Homematic: gateway first, then all paired devices."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class HomematicInstaller(BindingInstaller):
    binding = "homematic"
    title = "Homematic"
    docs = "https://www.openhab.org/addons/bindings/homematic/"
    tested = "configuration"
    manual_steps = (
        "Allow the openHAB computer in the firewall of the CCU (XML-RPC and Remote "
        "HomeMatic script API: full access).",)
    questions = (Question("gateway", "Address of the CCU, RaspberryMatic or Homegear"),)
    discovery_rounds = 2
    settle_timeout = 90  # reading all devices from the CCU takes time

    def manual_things(self):
        yield ThingSpec("homematic:bridge:ccu", "Homematic CCU",
                        config={"gatewayAddress": self.answers["gateway"]})
