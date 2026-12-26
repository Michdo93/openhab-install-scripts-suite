"""Home Assistant MQTT Discovery: devices that announce themselves on a broker."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class HomeassistantInstaller(BindingInstaller):
    binding = "homeassistant"
    title = "MQTT Discovery"
    prefix = "MQTT"
    docs = "https://www.openhab.org/addons/bindings/homeassistant/"
    tested = "software"
    addons = ("binding-mqtt",)
    questions = (
        Question("host", "Host name of the MQTT broker", "localhost"),
        Question("port", "Port of the MQTT broker", 1883),
        Question("username", "User name (empty for none)", ""),
        Question("password", "Password (empty for none)", "", secret=True),
    )

    def manual_things(self):
        brokers = [t for t in self.api.things_of("mqtt") if t["thingTypeUID"] == "mqtt:broker"]
        if brokers:  # one connection is enough, do not add a second one
            return
        config = {"host": self.answers["host"], "port": int(self.answers["port"]),
                  "secure": False}
        config |= {k: self.answers[k] for k in ("username", "password") if self.answers[k]}
        yield ThingSpec("mqtt:broker:suite", "MQTT broker", config=config)
