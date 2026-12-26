"""Tests that need no openHAB."""
import pytest

from openhab_install_scripts_suite import deploy, mapping, naming, render
from openhab_install_scripts_suite.config import Config, SetupError
from openhab_install_scripts_suite.model import ItemSpec, ThingSpec
from openhab_install_scripts_suite.openhab_api import checked
from openhab_install_scripts_suite.registry import find_scripts, load_script
from openhab_install_scripts_suite.report import FAIL, OK, Report


@pytest.mark.parametrize("text, expected", [
    ("Stehlampe (Küche)", "Stehlampe_Kueche"), ("Café 2", "Cafe_2"), ("größe", "Groesse")])
def test_item_part(text, expected):
    assert naming.item_part(text) == expected


def test_channel_part():
    assert naming.channel_part("color-temperature") == "ColorTemperature"
    assert naming.channel_part("rise#start") == "RiseStart"


def test_names_are_unique_and_valid():
    names = naming.NameRegistry()
    assert [names.unique("Hue", "Lampe") for _ in range(3)] == [
        "Hue_Lampe", "Hue_Lampe_2", "Hue_Lampe_3"]
    assert names.unique("3D") == "_3D"


@pytest.mark.parametrize("value, expected", [
    (True, "true"), (5, "5"), (2.5, "2.5"), ('a"b\\c', '"a\\"b\\\\c"'), (["a", "b"], '"a", "b"')])
def test_quote(value, expected):
    assert render.quote(value) == expected


CHANNELS = [
    {"id": "volume", "itemType": "Dimmer", "channelTypeUID": "x:volume"},
    {"id": "led", "itemType": "Switch", "channelTypeUID": "x:led"},
    {"id": "event", "kind": "TRIGGER", "channelTypeUID": "x:event"},
]
TYPES = {"x:led": {"advanced": True}}


def test_select_channels():
    def ids(patterns):
        return [c["id"] for c in mapping.select_channels(CHANNELS, TYPES, patterns)]
    assert ids(()) == ["volume"]               # without "advanced" and without triggers
    assert ids(("led", "vol*")) == ["led", "volume"]  # order of the patterns


@pytest.mark.parametrize("item_type, state, expected", [
    ("Switch", {}, "Switch"), ("Switch", {"readOnly": True}, "Text"), ("Dimmer", {}, "Slider"),
    ("Contact", {}, "Text"), ("Player", {}, "Default"), ("Color", {}, "Colorpicker"),
    ("String", {"options": [{"value": "A", "label": "a"}]}, "Selection"),
    ("Number", {"minimum": 0, "maximum": 10}, "Setpoint"), ("Number:Temperature", {}, "Text")])
def test_widget_for(item_type, state, expected):
    assert mapping.widget_for(ItemSpec(item_type, "X"), state).type == expected


def test_setpoint_step_is_usable():
    widget = mapping.widget_for(ItemSpec("Number", "X"), {"minimum": 1000, "maximum": 10000})
    assert widget.options["step"] == 100


def test_things_template():
    text = render.environment().get_template("things.j2").render(things=[
        ThingSpec("a:b:c", "L", {"x": "y", "n": 1}, bridge_uid="a:br:1", location="Flur")])
    assert text == 'Thing a:b:c "L" (a:br:1) @ "Flur" [\n    x="y",\n    n=1\n]\n'


@pytest.fixture
def deployer(tmp_path):
    return lambda force=False: deploy.Deployer("hue", tmp_path / "out", tmp_path / "conf", force)


def test_deploy_is_idempotent(deployer):
    assert deployer().write("items", "Switch A\n") == "deployed"
    assert deployer().write("items", "Switch A\n") == "unchanged"
    assert deployer().write("items", "Switch B\n") == "deployed"


def test_deploy_keeps_edited_files(deployer):
    deployer().write("items", "Switch A\n")
    target = deployer().target("items")
    target.write_text(target.read_text() + "// mine\n")
    assert deployer().write("items", "Switch B\n") == "kept"
    assert "// mine" in target.read_text()
    assert deployer().remove("items") == "kept"
    assert deployer(force=True).write("items", "Switch B\n") == "deployed"
    assert len(list((deployer().output / "backup").iterdir())) == 1
    assert deployer().remove("items") == "removed"


def test_deploy_keeps_foreign_files(deployer):
    target = deployer().target("things")
    target.parent.mkdir(parents=True)
    target.write_text("Thing a:b:c\n")
    assert deployer().write("things", "Thing x:y:z\n") == "kept"


def test_report(tmp_path):
    report = Report("hue", "5.3.0", quiet=True)
    report.begin("Things")
    report.check(True, "good")
    report.check(False, "bad", "reason")
    assert report.failed and report.counts == {OK: 1, FAIL: 1}
    assert "- **FAIL** bad (reason)" in report.save(tmp_path).read_text()


@pytest.mark.parametrize("env, message", [
    ({}, "OPENHAB_URL is missing"), ({"OPENHAB_URL": "openhab:8080"}, "must start with"),
    ({"OPENHAB_URL": "http://x"}, "Set OPENHAB_TOKEN")])
def test_config_errors(env, message, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in ("URL", "TOKEN", "USERNAME", "PASSWORD", "CONF"):
        monkeypatch.delenv(f"OPENHAB_{name}", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SetupError, match=message):
        Config.from_env()


@pytest.mark.parametrize("name", find_scripts())
def test_script_is_complete(name):
    script = load_script(find_scripts()[name])
    assert script.binding == name
    assert script.title and script.docs.startswith("https://www.openhab.org/")
    assert script.tested in ("device", "simulator", "software", "configuration", "untested")


def test_errors_of_the_client_library_are_noticed():
    assert checked([1]) == [1]
    with pytest.raises(SetupError, match="Thing not found"):
        checked({"error": "Thing not found."})
