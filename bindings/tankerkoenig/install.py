"""Tankerkönig: petrol prices in Germany."""

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec


class TankerkoenigInstaller(BindingInstaller):
    binding = "tankerkoenig"
    title = "Tankerkönig"
    docs = "https://www.openhab.org/addons/bindings/tankerkoenig/"
    tested = "configuration"
    manual_steps = ("Request an API key at https://creativecommons.tankerkoenig.de.",)
    questions = (
        Question("apikey", "API key of Tankerkönig", secret=True),
        Question("stations", "IDs of the petrol stations, separated by commas"),
    )

    def manual_things(self):
        yield ThingSpec("tankerkoenig:webservice:api", "Tankerkönig",
                        config={"apikey": self.answers["apikey"]})
        stations = self.answers["stations"]
        if isinstance(stations, str):
            stations = [s.strip() for s in stations.split(",")]
        for number, station in enumerate(stations, 1):
            yield ThingSpec(f"tankerkoenig:station:api:{number}", f"Tankstelle {number}",
                            config={"locationid": station},
                            bridge_uid="tankerkoenig:webservice:api")
