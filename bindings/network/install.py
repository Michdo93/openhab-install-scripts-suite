"""Network: is a device reachable? Works with everything that answers a ping."""

from openhab_install_scripts_suite import BindingInstaller, ThingSpec
from openhab_install_scripts_suite.config import SetupError
from openhab_install_scripts_suite.naming import thing_id


class NetworkInstaller(BindingInstaller):
    binding = "network"
    title = "Network"
    docs = "https://www.openhab.org/addons/bindings/network/"
    tested = "software"
    channels = ("online", "latency", "lastseen")
    discovery_rounds = 0  # a scan would find every phone of every guest

    def manual_things(self):
        devices = self.setting("devices", {})
        if not devices:
            raise SetupError("List the devices in the answers file: [network] "
                             'devices = {Router = "192.168.0.1"}')
        for name, host in devices.items():
            yield ThingSpec(f"network:pingdevice:{thing_id(name)}", name,
                            config={"hostname": host, "refreshInterval": 60000})
