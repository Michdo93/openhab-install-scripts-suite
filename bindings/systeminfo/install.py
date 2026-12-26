"""Systeminfo: load, memory and storage of the computer that runs openHAB."""

from openhab_install_scripts_suite import BindingInstaller


class SysteminfoInstaller(BindingInstaller):
    binding = "systeminfo"
    title = "Systeminfo"
    docs = "https://www.openhab.org/addons/bindings/systeminfo/"
    tested = "software"
    channels = ("cpu#name", "cpu#load", "cpu#load1", "cpu#uptime", "memory#usedPercent",
                "storage*#usedPercent")
