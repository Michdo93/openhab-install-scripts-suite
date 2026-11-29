# Binding examples

Run an example with `oh-suite <binding-id>`. The script installs the add-on if it is missing, checks discovery and configured Things, lists channels from the openHAB REST API, and writes a `.things` note plus a setup guide under `generated/<binding-id>/`. Review and complete configuration before deployment. The generic examples do not approve Inbox entries or send commands to devices.

| Binding | ID | Setup prerequisite |
| --- | --- | --- |
| Amazon Echo Control | `amazonechocontrol` | Configure an account Bridge and authorize it at `/amazonechocontrol`. |
| Astro | `astro` | Set the openHAB system location, or provide coordinates in the Thing configuration. |
| deCONZ | `deconz` | Add the Bridge and authorize its API key. |
| digitalSTROM | `digitalstrom` | Configure the server address and account credentials or application token. |
| Doorbird | `doorbird` | Configure device address and credentials manually; auto-discovery is not supported. |
| DWD Pollenflug | `dwdpollenflug` | Add a region Thing with the matching DWD region or part-region ID. |
| DWD Unwetter | `dwdunwetter` | Add a warning Thing with the DWD warning-cell ID for a German municipality. |
| Home Assistant | `homeassistant` | Configure an MQTT Broker Bridge and publish Home Assistant MQTT Discovery topics. |
| Homematic | `homematic` | Configure a supported CCU, RaspberryMatic, Homegear, or compatible gateway and its firewall. |
| Kodi | `kodi` | Enable Kodi JSON-RPC and configure the host and credentials. |
| Miele Cloud | `mielecloud` | Obtain Miele developer credentials and authorize the account at `/mielecloud`. |
| Neato | `neato` | Configure the Neato cloud account Bridge before discovery. |
| Netatmo | `netatmo` | Configure and authorize the account using the binding OAuth flow. |
| OpenWeatherMap | `openweathermap` | Configure an API key and location coordinates. |
| Samsung TV | `samsungtv` | Turn on the TV for discovery and accept the remote-control prompt. |
| Somfy TaHoma | `somfytahoma` | Configure the TaHoma account Bridge and authorize the cloud connection. |
| Sony PlayStation | `playstation` | PS4 pairing requires a credential from PS4-Waker and a one-time code from the console. |
| Systeminfo | `systeminfo` | Add the local Systeminfo Thing for the host running openHAB. |
| Tankerkönig | `tankerkoenig` | Legacy integration documented for openHAB 5.1; requires an API key and station IDs. Verify compatibility with your openHAB version. |

See the official binding documentation for complete Thing configuration, channel types, account requirements, and device-specific limitations:

- [Amazon Echo Control](https://www.openhab.org/addons/bindings/amazonechocontrol/), [Astro](https://www.openhab.org/addons/bindings/astro/), [deCONZ](https://www.openhab.org/addons/bindings/deconz/), [digitalSTROM](https://www.openhab.org/addons/bindings/digitalstrom/)
- [Doorbird](https://www.openhab.org/addons/bindings/doorbird/), [DWD Pollenflug](https://www.openhab.org/addons/bindings/dwdpollenflug/), [DWD Unwetter](https://www.openhab.org/addons/bindings/dwdunwetter/), [Home Assistant](https://www.openhab.org/addons/bindings/homeassistant/)
- [Homematic](https://www.openhab.org/addons/bindings/homematic/), [Kodi](https://www.openhab.org/addons/bindings/kodi/), [Miele Cloud](https://www.openhab.org/addons/bindings/mielecloud/), [Neato](https://www.openhab.org/addons/bindings/neato/)
- [Netatmo](https://www.openhab.org/addons/bindings/netatmo/), [OpenWeatherMap](https://www.openhab.org/addons/bindings/openweathermap/), [Samsung TV](https://www.openhab.org/addons/bindings/samsungtv/), [Somfy TaHoma](https://www.openhab.org/addons/bindings/somfytahoma/)
- [Sony PlayStation](https://www.openhab.org/addons/bindings/playstation/), [Systeminfo](https://www.openhab.org/addons/bindings/systeminfo/), [Tankerkönig (openHAB 5.1 docs)](https://v51.openhab.org/addons/bindings/tankerkoenig/)
