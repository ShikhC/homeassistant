"""Dashboards: every irrigation and pump entity they show must exist, and the
caretaker's dashboard must not offer owner-only actions."""
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_irrigation_package as irr  # noqa: E402

FARM = (ROOT / "config/dashboards/security.yaml").read_text()
SETTINGS = (ROOT / "config/dashboards/settings.yaml").read_text()
PUMP = yaml.safe_load((ROOT / "config/packages/pump.yaml").read_text())
CFG = yaml.load((ROOT / "config/configuration.yaml").read_text(), irr.Loader)
INV = yaml.safe_load((ROOT / "inventory/devices.yaml").read_text())


def pump_entities() -> set[str]:
    out = set()
    for key in ("input_number", "input_boolean", "timer"):
        out |= {f"{key}.{k}" for k in PUMP[key]}
    out |= {f"sensor.{k}" for k in PUMP["utility_meter"]}
    out |= {f"script.{k}" for k in PUMP["script"]}
    for block in PUMP["template"]:
        out |= {f"binary_sensor.{irr.slug(e['name'])}" for e in block.get("binary_sensor", [])}
    # Zigbee2MQTT entities of the two BASIC-ZB1GSPs.
    for d in INV["devices"]:
        if d["model"] == "BASIC-ZB1GSP":
            out |= {f"switch.{d['name']}", f"sensor.{d['name']}_power", f"sensor.{d['name']}_energy"}
    return out


KNOWN = irr.esphome_entities() | irr.package_entities() | pump_entities()
PATTERN = r"\b(?:sensor|binary_sensor|number|switch|button|timer|script|input_\w+)\.(?:irrigation|pump)[a-z0-9_]*"


def test_dashboard_entities_exist():
    refs = set(re.findall(PATTERN, FARM + SETTINGS))
    assert refs, "no irrigation or pump entities found"
    missing = sorted(refs - KNOWN)
    assert missing == [], f"dashboards show entities nobody provides: {missing}"


def test_settings_dashboard_is_admin_only():
    dash = CFG["lovelace"]["dashboards"]["farm-settings"]
    assert dash["require_admin"] is True
    assert dash["filename"] == "dashboards/settings.yaml"


def test_caretaker_dashboard_has_no_owner_actions():
    for owner_only in ("clear_fault", "pump_2hp_reset_fault", "number.irrigation_", "input_number.irrigation_auto_adjust_pct"):
        assert owner_only not in FARM, owner_only
    # The 7.5 hp kill switch is shown, but can only be blocked here, not allowed.
    assert "script.pump_main_block" in FARM
    assert not re.search(r"entity: switch\.pump\n(\s+\S.*\n)*?\s+features: \[\{type: toggle\}\]", FARM)
