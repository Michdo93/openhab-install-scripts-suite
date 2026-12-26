"""digitalSTROM: server first, then all devices and scenes."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class DigitalstromInstaller(BindingInstaller):
    binding = "digitalstrom"
    title = "digitalSTROM"
    docs = "https://www.openhab.org/addons/bindings/digitalstrom/"
    tested = "configuration"
    questions = (
        Question("host", "Address of the digitalSTROM server", "dss.local"),
        Question("username", "User name", "dssadmin"),
        Question("password", "Password", secret=True),
    )
    discovery_rounds = 2

    def manual_things(self):
        yield ThingSpec("digitalstrom:dssBridge:main", "digitalSTROM server", config={
            "dSSAddress": self.answers["host"], "userName": self.answers["username"],
            "password": self.answers["password"]})
