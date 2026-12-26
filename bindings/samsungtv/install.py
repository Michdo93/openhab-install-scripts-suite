"""Samsung TV: found by UPnP while the TV is on."""

from openhab_install_scripts_suite import BindingInstaller


class SamsungTvInstaller(BindingInstaller):
    binding = "samsungtv"
    title = "Samsung TV"
    docs = "https://www.openhab.org/addons/bindings/samsungtv/"
    tested = "untested"
    manual_steps = (
        "Switch the TV on, otherwise it is not found.",
        "Accept the connection on the TV when it asks.",)
    channels = ("power", "volume", "mute", "sourceName", "channelName", "keyCode")
