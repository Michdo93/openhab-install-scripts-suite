"""Philips Hue: Bridge with link button, then lights and sensors (API v2)."""

import requests
import urllib3

from openhab_install_scripts_suite import ActiveTest, BindingInstaller, RuleSpec
from openhab_install_scripts_suite.config import SetupError
from openhab_install_scripts_suite.openhab_api import wait_for


class HueInstaller(BindingInstaller):
    binding = "hue"
    title = "Philips Hue"
    prefix = "Hue"
    docs = "https://www.openhab.org/addons/bindings/hue/"
    tested = "simulator"
    manual_steps = ("Be ready to press the link button on the Hue Bridge.",)
    thing_types = ("bridge-api2", "device")
    channels = ("switch", "brightness", "color", "color-temperature-abs", "motion",
                "temperature", "light-level", "battery-level", "button-last-event")
    discovery_rounds = 2  # the Bridge finds its devices only when it is online

    def thing_from_inbox(self, entry):
        thing = super().thing_from_inbox(entry)
        if entry["thingTypeUID"] == "hue:bridge-api2":
            thing.config["applicationKey"] = (self.setting("application_key")
                                              or self.create_key(thing.config["ipAddress"]))
            if self.setting("self_signed"):  # simulator or Bridge with an own certificate
                thing.config["useSelfSignedCertificate"] = True
        return thing

    def create_key(self, host):
        """Asks the Bridge for a key until somebody presses the link button."""
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        session = requests.Session()
        session.trust_env = False  # the Bridge is in the local network, never use a proxy

        def request_key():
            answer = session.post(f"https://{host}/api", timeout=5, verify=False, json={
                "devicetype": "openhab#oh-suite", "generateclientkey": True})
            return answer.json()[0].get("success", {}).get("username")

        seconds = self.setting("link_timeout", 60)
        print(f"  Press the link button on the Bridge {host} within {seconds} seconds.")
        if key := wait_for(request_key, seconds, 2):
            return key
        raise SetupError("The link button was not pressed. Start the script again.")

    def customize_item(self, item, channel):
        # A color light needs no separate brightness Item: Color contains it.
        ids = {c["id"] for c in self.thing_channels(item.thing_uid)}
        if channel["id"] == "brightness" and "color" in ids:
            return None
        return item

    def rules(self):
        lights = self.find_items("switch")
        wanted = self.setting("motion_light", lights[0].name if lights else None)
        for motion in self.find_items("motion"):
            if wanted:
                yield RuleSpec("motion_light", f"Hue: {motion.name} switches light", {
                    "motion": motion.name, "light": wanted})

    def active_tests(self):
        for item in self.find_items("switch"):
            yield ActiveTest(item.name, "ON")
