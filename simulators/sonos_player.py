"""Simulated Sonos player (UPnP) for testing without hardware.

Implements what the openHAB Sonos binding needs: SSDP discovery, the device
description, a subset of the SOAP actions and GENA events.

    python simulators/sonos_player.py --room Küche

This is a test tool, not a Sonos product, and it is not a full emulation.
"""
from __future__ import annotations

import argparse
import http.client
import re
import socket
import struct
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from xml.sax.saxutils import escape, unescape

GROUP, SSDP_PORT = "239.255.255.250", 1900
SERVER = "Linux UPnP/1.0 Simulator/1.0 (ZPS1)"

# service -> action -> (input arguments, output arguments)
SERVICES: dict[str, dict[str, tuple[list[str], list[str]]]] = {
    "DeviceProperties": {
        "GetZoneInfo": ([], ["SerialNumber", "SoftwareVersion", "DisplaySoftwareVersion", "HardwareVersion",
                             "IPAddress", "MACAddress", "CopyrightInfo", "ExtraInfo", "HTAudioIn", "Flags"]),
        "GetZoneAttributes": ([], ["CurrentZoneName", "CurrentIcon", "CurrentConfiguration"]),
        "GetLEDState": ([], ["CurrentLEDState"]),
        "SetLEDState": (["DesiredLEDState"], []),
        "GetButtonLockState": ([], ["CurrentButtonLockState"]),
        "SetButtonLockState": (["DesiredButtonLockState"], []),
    },
    "ZoneGroupTopology": {"GetZoneGroupState": ([], ["ZoneGroupState"])},
    "GroupManagement": {"AddMember": (["MemberID"], ["CurrentTransportSettings", "GroupUUIDJoined"])},
    "AlarmClock": {"ListAlarms": ([], ["CurrentAlarmList", "CurrentAlarmListVersion"]),
                   "GetTimeNow": ([], ["CurrentUTCTime", "CurrentLocalTime", "CurrentTimeZone"])},
    "ContentDirectory": {"Browse": (["ObjectID", "BrowseFlag", "Filter", "StartingIndex", "RequestedCount",
                                     "SortCriteria"], ["Result", "NumberReturned", "TotalMatches", "UpdateID"])},
    "RenderingControl": {
        "GetVolume": (["InstanceID", "Channel"], ["CurrentVolume"]),
        "SetVolume": (["InstanceID", "Channel", "DesiredVolume"], []),
        "GetMute": (["InstanceID", "Channel"], ["CurrentMute"]),
        "SetMute": (["InstanceID", "Channel", "DesiredMute"], []),
        "SetBass": (["InstanceID", "DesiredBass"], []),
        "SetTreble": (["InstanceID", "DesiredTreble"], []),
        "SetLoudness": (["InstanceID", "Channel", "DesiredLoudness"], []),
    },
    "AVTransport": {
        "Play": (["InstanceID", "Speed"], []), "Pause": (["InstanceID"], []), "Stop": (["InstanceID"], []),
        "Next": (["InstanceID"], []), "Previous": (["InstanceID"], []),
        "SetPlayMode": (["InstanceID", "NewPlayMode"], []),
        "GetTransportInfo": (["InstanceID"], ["CurrentTransportState", "CurrentTransportStatus", "CurrentSpeed"]),
        "GetMediaInfo": (["InstanceID"], ["NrTracks", "MediaDuration", "CurrentURI", "CurrentURIMetaData"]),
        "GetPositionInfo": (["InstanceID"], ["Track", "TrackDuration", "TrackMetaData", "TrackURI", "RelTime"]),
        "GetRemainingSleepTimerDuration": (["InstanceID"], ["RemainingSleepTimerDuration",
                                                            "CurrentSleepTimerGeneration"]),
        "GetRunningAlarmProperties": (["InstanceID"], ["AlarmID", "GroupID", "LoggedStartTime"]),
    },
}
EVENTED = {"DeviceProperties": ["ZoneName"], "ZoneGroupTopology": ["ZoneGroupState"],
           "GroupManagement": ["GroupCoordinatorIsLocal", "LocalGroupUUID"], "AlarmClock": ["AlarmListVersion"],
           "ContentDirectory": ["ContainerUpdateIDs"], "RenderingControl": ["LastChange"],
           "AVTransport": ["LastChange"]}
RENDERER, MEDIASERVER = ("RenderingControl", "AVTransport"), ("ContentDirectory",)


class Player:
    def __init__(self, ip: str, port: int, room: str, model: str, serial: str) -> None:
        self.ip, self.port, self.room, self.model = ip, port, room, model
        self.udn = f"RINCON_{serial}01400"
        self.serial = serial
        self.state = {"volume": 20, "mute": 0, "bass": 0, "treble": 0, "loudness": 1, "led": "On",
                      "lock": "Off", "transport": "STOPPED", "mode": "NORMAL"}
        self.subscribers: dict[str, tuple[str, str]] = {}  # sid -> (service, callback url)
        self.lock = threading.Lock()

    @property
    def location(self) -> str:
        return f"http://{self.ip}:{self.port}/xml/device_description.xml"

    # ---- descriptions -------------------------------------------------
    def description(self) -> str:
        def services(names) -> str:
            return "".join(
                f"<service><serviceType>urn:schemas-upnp-org:service:{n}:1</serviceType>"
                f"<serviceId>urn:upnp-org:serviceId:{n}</serviceId><controlURL>/{n}/Control</controlURL>"
                f"<eventSubURL>/{n}/Event</eventSubURL><SCPDURL>/xml/{n}1.xml</SCPDURL></service>" for n in names)

        def head(kind: str, suffix: str) -> str:
            return (f"<deviceType>urn:schemas-upnp-org:device:{kind}:1</deviceType>"
                    f"<friendlyName>{self.ip} - {self.model} - {escape(self.room)}</friendlyName>"
                    "<manufacturer>Sonos, Inc. (Simulator)</manufacturer>"
                    f"<modelNumber>SIM1</modelNumber><modelName>{self.model}</modelName><UDN>uuid:{self.udn}{suffix}</UDN>")

        root = [n for n in SERVICES if n not in RENDERER + MEDIASERVER]
        return ('<?xml version="1.0" encoding="utf-8"?><root xmlns="urn:schemas-upnp-org:device-1-0">'
                "<specVersion><major>1</major><minor>0</minor></specVersion><device>"
                + head("ZonePlayer", "")
                + f"<softwareVersion>80.1-00000</softwareVersion><hardwareVersion>1.0.0</hardwareVersion>"
                  f"<serialNum>{self.serial}</serialNum><displayVersion>16.0</displayVersion>"
                  f"<roomName>{escape(self.room)}</roomName><serviceList>{services(root)}</serviceList><deviceList>"
                  f"<device>{head('MediaServer', '_MS')}<serviceList>{services(MEDIASERVER)}</serviceList></device>"
                  f"<device>{head('MediaRenderer', '_MR')}<serviceList>{services(RENDERER)}</serviceList></device>"
                  "</deviceList></device></root>")

    @staticmethod
    def scpd(service: str) -> str:
        actions, variables = "", dict.fromkeys(EVENTED[service], "yes")
        for action, (inputs, outputs) in SERVICES[service].items():
            args = ""
            for direction, names in (("in", inputs), ("out", outputs)):
                for name in names:
                    variables.setdefault(f"A_{name}", "no")
                    args += (f"<argument><name>{name}</name><direction>{direction}</direction>"
                             f"<relatedStateVariable>A_{name}</relatedStateVariable></argument>")
            actions += f"<action><name>{action}</name><argumentList>{args}</argumentList></action>"
        table = "".join(f'<stateVariable sendEvents="{ev}"><name>{n}</name><dataType>string</dataType></stateVariable>'
                        for n, ev in variables.items())
        return ('<?xml version="1.0" encoding="utf-8"?><scpd xmlns="urn:schemas-upnp-org:service-1-0">'
                "<specVersion><major>1</major><minor>0</minor></specVersion>"
                f"<actionList>{actions}</actionList><serviceStateTable>{table}</serviceStateTable></scpd>")

    # ---- actions --------------------------------------------------------
    def group_state(self) -> str:
        return (f'<ZoneGroupState><ZoneGroups><ZoneGroup Coordinator="{self.udn}" ID="{self.udn}:1">'
                f'<ZoneGroupMember UUID="{self.udn}" Location="{self.location}" ZoneName="{escape(self.room)}" '
                'SoftwareVersion="80.1-00000"/></ZoneGroup></ZoneGroups><VanishedDevices/></ZoneGroupState>')

    def act(self, service: str, action: str, args: dict[str, str]) -> dict[str, str]:
        s = self.state
        setters = {"SetVolume": ("volume", "DesiredVolume", int), "SetMute": ("mute", "DesiredMute", self._bool),
                   "SetBass": ("bass", "DesiredBass", int), "SetTreble": ("treble", "DesiredTreble", int),
                   "SetLoudness": ("loudness", "DesiredLoudness", self._bool),
                   "SetLEDState": ("led", "DesiredLEDState", str), "SetPlayMode": ("mode", "NewPlayMode", str),
                   "SetButtonLockState": ("lock", "DesiredButtonLockState", str)}
        transport = {"Play": "PLAYING", "Pause": "PAUSED_PLAYBACK", "Stop": "STOPPED"}
        if action in setters:
            key, arg, convert = setters[action]
            s[key] = convert(args[arg])
        elif action in transport:
            s["transport"] = transport[action]
        if action in setters or action in transport or action in ("Next", "Previous"):
            print(f"[sonos] {self.room}: {action} {args}", flush=True)
            threading.Thread(target=self.notify, args=(service,), daemon=True).start()
        values = {
            "SerialNumber": self.serial, "SoftwareVersion": "80.1-00000", "DisplaySoftwareVersion": "16.0",
            "HardwareVersion": "1.0.0", "IPAddress": self.ip, "MACAddress": "00:0E:58:00:00:01", "HTAudioIn": "0",
            "Flags": "0", "CurrentZoneName": self.room, "CurrentLEDState": s["led"],
            "CurrentButtonLockState": s["lock"], "ZoneGroupState": self.group_state(),
            "CurrentAlarmList": "<Alarms></Alarms>", "CurrentAlarmListVersion": f"{self.udn}:1",
            "Result": '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"></DIDL-Lite>',
            "NumberReturned": "0", "TotalMatches": "0", "UpdateID": "1", "CurrentVolume": str(s["volume"]),
            "CurrentMute": str(s["mute"]), "CurrentTransportState": s["transport"], "CurrentTransportStatus": "OK",
            "CurrentSpeed": "1", "NrTracks": "0", "CurrentSleepTimerGeneration": "0",
        }
        return {name: values.get(name, "") for name in SERVICES[service][action][1]}

    @staticmethod
    def _bool(value: str) -> int:
        return int(value.lower() in ("1", "true", "yes"))

    # ---- events -----------------------------------------------------------
    def properties(self, service: str) -> dict[str, str]:
        s = self.state
        if service == "RenderingControl":
            return {"LastChange": '<Event xmlns="urn:schemas-upnp-org:metadata-1-0/RCS/"><InstanceID val="0">'
                                  f'<Volume channel="Master" val="{s["volume"]}"/><Mute channel="Master" val="{s["mute"]}"/>'
                                  f'<Bass val="{s["bass"]}"/><Treble val="{s["treble"]}"/>'
                                  f'<Loudness channel="Master" val="{s["loudness"]}"/><OutputFixed val="0"/>'
                                  "</InstanceID></Event>"}
        if service == "AVTransport":
            return {"LastChange": '<Event xmlns="urn:schemas-upnp-org:metadata-1-0/AVT/" '
                                  'xmlns:r="urn:schemas-rinconnetworks-com:metadata-1-0/"><InstanceID val="0">'
                                  f'<TransportState val="{s["transport"]}"/><CurrentPlayMode val="{s["mode"]}"/>'
                                  "</InstanceID></Event>"}
        return {"DeviceProperties": {"ZoneName": self.room}, "ZoneGroupTopology": {"ZoneGroupState": self.group_state()},
                "GroupManagement": {"GroupCoordinatorIsLocal": "1", "LocalGroupUUID": f"{self.udn}:1"},
                "AlarmClock": {"AlarmListVersion": f"{self.udn}:1"},
                "ContentDirectory": {"ContainerUpdateIDs": "Q:0,1"}}[service]

    def notify(self, service: str, only: str | None = None, seq: int = 1) -> None:
        body = ('<?xml version="1.0"?><e:propertyset xmlns:e="urn:schemas-upnp-org:event-1-0">'
                + "".join(f"<e:property><{k}>{escape(v)}</{k}></e:property>" for k, v in self.properties(service).items())
                + "</e:propertyset>").encode()
        with self.lock:
            targets = [(sid, cb) for sid, (svc, cb) in self.subscribers.items()
                       if svc == service and only in (None, sid)]
        for sid, callback in targets:
            url = urlparse(callback)
            try:
                con = http.client.HTTPConnection(url.hostname, url.port, timeout=5)
                con.request("NOTIFY", url.path, body, {"CONTENT-TYPE": 'text/xml; charset="utf-8"', "NT": "upnp:event",
                                                       "NTS": "upnp:propchange", "SID": sid, "SEQ": str(seq)})
                con.getresponse().read()
                con.close()
            except OSError as exc:
                print(f"[sonos] NOTIFY failed: {exc}", flush=True)


def handler_for(player: Player):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version, sys_version = SERVER, ""

        def log_message(self, *args) -> None:
            pass

        def reply(self, status: int, body: str = "", **headers) -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", 'text/xml; charset="utf-8"')
            self.send_header("Content-Length", str(len(data)))
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.path == "/xml/device_description.xml":
                return self.reply(200, player.description())
            match = re.fullmatch(r"/xml/(\w+)1\.xml", self.path)
            if match and match[1] in SERVICES:
                return self.reply(200, player.scpd(match[1]))
            self.reply(404)

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
            service = self.path.strip("/").split("/")[0]
            action = self.headers.get("SOAPACTION", "").strip('"').split("#")[-1]
            if action not in SERVICES.get(service, {}):
                print(f"[sonos] unsupported action {service}#{action}", flush=True)
                return self.reply(500)
            args = {k: unescape(v) for k, v in re.findall(r"<(\w+)>([^<]*)</\1>", body)}
            result = "".join(f"<{k}>{escape(v)}</{k}>" for k, v in player.act(service, action, args).items())
            self.reply(200, '<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
                            f'<u:{action}Response xmlns:u="urn:schemas-upnp-org:service:{service}:1">{result}'
                            f"</u:{action}Response></s:Body></s:Envelope>", EXT="")

        def do_SUBSCRIBE(self) -> None:
            service = self.path.strip("/").split("/")[0]
            sid = self.headers.get("SID")
            if sid is None:
                sid = f"uuid:{player.udn}_sub{uuid.uuid4().hex[:10]}"
                callback = self.headers.get("CALLBACK", "").strip("<>").split("><")[0]
                with player.lock:
                    player.subscribers[sid] = (service, callback)
                timer = threading.Timer(0.3, player.notify, (service, sid, 0))
                timer.daemon = True
                timer.start()
            self.reply(200, SID=sid, TIMEOUT="Second-1800")

        def do_UNSUBSCRIBE(self) -> None:
            with player.lock:
                player.subscribers.pop(self.headers.get("SID"), None)
            self.reply(200)

    return Handler


def ssdp_loop(player: Player) -> None:
    types = ["upnp:rootdevice", f"uuid:{player.udn}", "urn:schemas-upnp-org:device:ZonePlayer:1"]
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    sock.bind(("", SSDP_PORT))
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                    struct.pack("4s4s", socket.inet_aton(GROUP), socket.inet_aton(player.ip)))
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(player.ip))
    sock.settimeout(30)

    def usn(st: str) -> str:
        return st if st.startswith("uuid:") else f"uuid:{player.udn}::{st}"

    def announce() -> None:
        for st in types:
            sock.sendto((f"NOTIFY * HTTP/1.1\r\nHOST: {GROUP}:{SSDP_PORT}\r\nCACHE-CONTROL: max-age=1800\r\n"
                         f"LOCATION: {player.location}\r\nNT: {st}\r\nNTS: ssdp:alive\r\nSERVER: {SERVER}\r\n"
                         f"USN: {usn(st)}\r\n\r\n").encode(), (GROUP, SSDP_PORT))

    announce()
    while True:
        try:
            data, address = sock.recvfrom(4096)
        except socket.timeout:
            announce()
            continue
        text = data.decode(errors="replace")
        if not text.startswith("M-SEARCH"):
            continue
        wanted = re.search(r"^ST:\s*(.+?)\s*$", text, re.M | re.I)
        for st in types:
            if wanted and wanted[1] in ("ssdp:all", st):
                sock.sendto((f"HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nEXT:\r\nLOCATION: {player.location}\r\n"
                             f"SERVER: {SERVER}\r\nST: {st}\r\nUSN: {usn(st)}\r\n\r\n").encode(), address)


def own_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((GROUP, SSDP_PORT))
        return s.getsockname()[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ip", default=None, help="IP address to announce (default: detected)")
    parser.add_argument("--port", type=int, default=1400)
    parser.add_argument("--room", default="Küche")
    parser.add_argument("--model", default="Sonos One")
    parser.add_argument("--serial", default="000E58000001", help="12 hex digits, part of the UDN")
    args = parser.parse_args()
    player = Player(args.ip or own_ip(), args.port, args.room, args.model, args.serial)
    server = ThreadingHTTPServer((player.ip, player.port), handler_for(player))
    threading.Thread(target=ssdp_loop, args=(player,), daemon=True).start()
    print(f"[sonos] simulated {player.model} '{player.room}' ({player.udn}) at {player.location}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
