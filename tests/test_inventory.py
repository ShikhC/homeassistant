import re
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import inventory  # noqa: E402

INV = inventory.load(pathlib.Path(__file__).resolve().parents[1] / "inventory/devices.yaml")
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def test_names_unique():
    names = [d["name"] for d in INV["devices"]]
    assert len(names) == len(set(names)), "duplicate friendly names"


def test_names_valid():
    bad = [d["name"] for d in INV["devices"] if not NAME_RE.match(d["name"])]
    assert bad == [], f"invalid friendly names: {bad}"


def test_outputs_match_model():
    for d in INV["devices"]:
        gangs = INV["gangs"].get(d["model"])
        if gangs is None:
            assert "outputs" not in d, f"{d['name']} has outputs but model has no gangs"
            continue
        assert set(d["outputs"]) == {f"l{i}" for i in range(1, gangs + 1)}, d["name"]


def test_owned_not_exceeded():
    b = inventory.budget(INV)
    over = {m: v for m, v in b.items() if v["assigned_owned"] > v["owned"]}
    assert over == {}, f"more owned devices assigned than in stock: {over}"


def test_budget_matches_spec():
    b = inventory.budget(INV)
    assert b["MINI-ZB2GS"]["to_buy"] == 0
    assert b["MINI-ZB2GS"]["spare"] == 0
    assert b["BASIC-ZB1GSP"]["spare"] == 0
    assert b["SNZB-03PR2"]["spare"] == 0
    assert b["SNZB-04PR1"]["spare"] == 0
    assert b["SNZB-04P"]["spare"] == 2
    assert b["4CH-PRO-R3"]["spare"] == 2
    assert inventory.spare_outputs(INV) == [
        "storage_fans_b.l2",
        "storage_fans_b.l3",
        "storage_fans_b.l4",
    ]


def test_total_outputs():
    # 21 Zigbee + 8 storage-fan Wi-Fi (3 spare) + 8 irrigation controller
    assert inventory.total_outputs(INV) == 37


def test_render_markdown_lists_every_device():
    md = inventory.render_markdown(INV)
    for d in INV["devices"]:
        assert f"`{d['name']}`" in md


def test_models_in_stock():
    unknown = [d["name"] for d in INV["devices"] if d["model"] not in INV["stock"]]
    assert unknown == [], f"devices with a model missing from stock: {unknown}"


def test_gangs_models_in_stock():
    assert set(INV["gangs"]) <= set(INV["stock"])


def test_check_rejects_unknown_model(tmp_path):
    inv = dict(INV)
    inv["devices"] = INV["devices"] + [
        {"name": "door_extra", "model": "SNZB-04PR", "status": "owned", "location": "x"}
    ]
    errs = inventory.violations(inv)
    assert any("door_extra" in e and "SNZB-04PR" in e for e in errs), errs
