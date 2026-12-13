import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEXT = (ROOT / "config/packages/pump.yaml").read_text()
PKG = yaml.safe_load(TEXT)
INV = yaml.safe_load((ROOT / "inventory/devices.yaml").read_text())


def test_zigbee_pumps_are_in_the_inventory():
    names = {d["name"]: d["model"] for d in INV["devices"]}
    for ent in set(re.findall(r"\b(?:switch|sensor)\.(pump(?:_2hp)?)(?:_[a-z]+)?\b", TEXT)):
        assert names.get(ent) == "BASIC-ZB1GSP", ent


def test_nothing_turns_the_main_pump_kill_switch_on():
    # The 7.5 hp is started only by the controller; HA may only block it.
    for block in list(PKG["script"].values()) + PKG["automation"]:
        for step in yaml.safe_load(yaml.dump(block)).get("sequence", []) + block.get("actions", []):
            dumped = yaml.dump(step)
            if "switch.turn_on" in dumped:
                assert "switch.pump\n" not in dumped and "switch.pump}" not in dumped, dumped
                assert "switch.pump_2hp" in dumped, dumped


def test_both_pumps_never_run_together():
    start = yaml.dump(PKG["script"]["pump_2hp_start"])
    assert "binary_sensor.irrigation_pump_running" in start
    ids = {a["id"] for a in PKG["automation"]}
    assert "pump_never_both" in ids


def test_automation_ids_unique_across_packages():
    ids = [a["id"] for a in PKG["automation"]]
    irr = yaml.safe_load((ROOT / "config/packages/irrigation.yaml").read_text())
    ids += [a["id"] for a in irr["automation"]]
    assert len(ids) == len(set(ids))
