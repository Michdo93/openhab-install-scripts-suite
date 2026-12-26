"""NTP: date and time from a time server."""

from openhab_install_scripts_suite import BindingInstaller


class NtpInstaller(BindingInstaller):
    binding = "ntp"
    title = "NTP"
    docs = "https://www.openhab.org/addons/bindings/ntp/"
    tested = "software"
    channels = ("dateTime",)

    def thing_from_inbox(self, entry):
        thing = super().thing_from_inbox(entry)
        thing.config["hostname"] = self.setting("hostname", "0.pool.ntp.org")
        return thing
