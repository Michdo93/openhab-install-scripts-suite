"""DoorBird: door stations, no discovery."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class DoorbirdInstaller(BindingInstaller):
    binding = "doorbird"
    title = "DoorBird"
    docs = "https://www.openhab.org/addons/bindings/doorbird/"
    tested = "configuration"
    questions = (
        Question("host", "Address of the door station"),
        Question("username", "User name (with API-Operator permission)"),
        Question("password", "Password", secret=True),
        Question("model", "Model: d101 or d210x", "d101"),
    )
    channels = ("doorbell", "motion", "openDoor1", "openDoor2", "light", "image",
                "doorbellTimestamp", "motionTimestamp")

    def manual_things(self):
        yield ThingSpec(f"doorbird:{self.answers['model']}:main", "DoorBird", config={
            "doorbirdHost": self.answers["host"], "userId": self.answers["username"],
            "userPassword": self.answers["password"]})
