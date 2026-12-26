"""OpenWeatherMap: current weather and forecast for the location of the house."""

from openhab import Services

from openhab_install_scripts_suite import BindingInstaller, Question, ThingSpec
from openhab_install_scripts_suite.config import SetupError


class OpenWeatherMapInstaller(BindingInstaller):
    binding = "openweathermap"
    title = "OpenWeatherMap"
    docs = "https://www.openhab.org/addons/bindings/openweathermap/"
    tested = "configuration"
    questions = (Question("apikey", "API key of OpenWeatherMap", secret=True),)
    discovery_rounds = 0  # discovery would add five variants of the same weather
    channels = ("current#condition", "current#temperature", "current#humidity",
                "current#wind-speed", "current#rain", "forecastHours03#temperature",
                "forecastHours03#condition")

    def manual_things(self):
        region = Services(self.client).getServiceConfig("org.openhab.i18n")
        location = self.setting("location") or region.get("location")
        if not location:
            raise SetupError("Set the location in Settings > Regional Settings, or 'location' "
                             "in the answers file.")
        yield ThingSpec("openweathermap:weather-api:api", "OpenWeatherMap", config={
            "apikey": self.answers["apikey"], "language": region.get("language", "en")})
        yield ThingSpec("openweathermap:weather-and-forecast:api:home", "Wetter",
                        config={"location": location},
                        bridge_uid="openweathermap:weather-api:api")
