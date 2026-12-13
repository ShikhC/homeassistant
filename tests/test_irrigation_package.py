"""The HA irrigation package must only use entities and actions that the
ESPHome controller (esphome/irrigation.yaml) or the package itself provides.
A renamed ESPHome entity otherwise breaks the package silently."""
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG_TEXT = (ROOT / "config/packages/irrigation.yaml").read_text()
DEVICE = "irrigation"


class Loader(yaml.SafeLoader):
    pass


def _tag(loader, suffix, node):
    return f"{suffix} {getattr(node, 'value', '')}"


Loader.add_multi_constructor("!", _tag)

PKG = yaml.load(PKG_TEXT, Loader)
ESP = yaml.load((ROOT / "esphome/irrigation.yaml").read_text(), Loader)
LINK = yaml.load((ROOT / "esphome/irrigation_screen_link.yaml").read_text(), Loader)


def slug(name: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", name.lower())).strip("_")


def esphome_entities() -> set[str]:
    domains = {"sensor": "sensor", "binary_sensor": "binary_sensor", "text_sensor": "sensor",
               "number": "number", "switch": "switch", "button": "button"}
    out = set()
    for cfg in (ESP, LINK):
        for key, domain in domains.items():
            for ent in cfg.get(key) or []:
                for e in [ent, ent.get("total") or {}]:
                    if e.get("name") and not e.get("internal"):
                        out.add(f"{domain}.{DEVICE}_{slug(e['name'])}")
    return out


def package_entities() -> set[str]:
    out = set()
    for key in ("input_boolean", "input_number", "input_datetime", "input_text", "input_select"):
        out |= {f"{key}.{k}" for k in PKG[key]}
    out |= {f"sensor.{k}" for k in PKG["utility_meter"]}
    for block in PKG["template"]:
        for domain in ("sensor", "binary_sensor"):
            out |= {f"{domain}.{slug(e['name'])}" for e in block.get(domain, [])}
    out |= {f"script.{k}" for k in PKG["script"]}
    return out


def test_every_irrigation_entity_exists():
    known = esphome_entities() | package_entities()
    pattern = r"\b(?:sensor|binary_sensor|number|switch|button|input_\w+|script)\.irrigation_[a-z0-9_]+('\s*~)?"
    refs = {(m.group(0).split("'")[0], bool(m.group(1))) for m in re.finditer(pattern, PKG_TEXT)}
    missing = []
    for r, is_prefix in refs:
        if is_prefix:  # built in a loop, e.g. 'sensor.irrigation_zone_' ~ z ~ '_water_owed'
            if not any(k.startswith(r) for k in known):
                missing.append(r)
        elif r not in known:
            missing.append(r)
    assert missing == [], f"entities not provided by ESPHome or this package: {sorted(missing)}"


def test_zone_loops_resolve():
    known = esphome_entities() | package_entities()
    for z in range(1, 7):
        assert f"sensor.irrigation_zone_{z}_water_owed" in known
        assert f"input_number.irrigation_z{z}_peak_litres" in known


def test_esphome_actions_exist():
    actions = {a["action"] for a in ESP["api"]["actions"]}
    used = set(re.findall(r"esphome\.irrigation_(\w+)", PKG_TEXT))
    assert used, "package calls no controller actions"
    assert used <= actions, f"unknown controller actions: {sorted(used - actions)}"


def test_automation_ids_unique():
    ids = [a["id"] for a in PKG["automation"]]
    assert len(ids) == len(set(ids))


def test_faults_are_never_cleared_automatically():
    # Clearing a fault is the owner's decision after reading it (spec §9).
    for a in PKG["automation"]:
        assert "clear_fault" not in yaml.dump(a), a["id"]
