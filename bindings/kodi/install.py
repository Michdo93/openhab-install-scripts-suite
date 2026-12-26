"""Kodi: media centers, found by UPnP or listed in the answers file."""

from openhab_install_scripts_suite import BindingInstaller, ThingSpec
from openhab_install_scripts_suite.naming import thing_id


class KodiInstaller(BindingInstaller):
    binding = "kodi"
    title = "Kodi"
    docs = "https://www.openhab.org/addons/bindings/kodi/"
    tested = "configuration"
    manual_steps = ("Enable remote control via HTTP and by programs on other systems in Kodi.",)
    channels = ("control", "volume", "mute", "title", "showtitle", "stop", "systemcommand")

    def manual_things(self):
        for host in self.setting("hosts", []):  # for players that discovery cannot reach
            yield ThingSpec(f"kodi:kodi:{thing_id(host)}", f"Kodi {host}",
                            config={"ipAddress": host, "port": 9090, "httpPort": 8080})
