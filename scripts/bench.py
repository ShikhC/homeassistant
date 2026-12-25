"""Bench control for the irrigation controller without Home Assistant.

Calls the same API actions HA uses, from a laptop on the same LAN:

    python scripts/bench.py status
    python scripts/bench.py run 1 200            # zone 1, 200 L
    python scripts/bench.py runs 200 200 200 0 0 0
    python scripts/bench.py stop
    python scripts/bench.py clear
    python scripts/bench.py dose 2 120           # 2 kg, at most 120 s

Needs aioesphomeapi, which comes with ESPHome. Reads irrigation_api_key from
esphome/secrets.yaml. Use --host with the board's IP if irrigation.local
does not resolve.
"""
import argparse
import asyncio
import inspect
import pathlib
import re
import sys

from aioesphomeapi import APIClient

SECRETS = pathlib.Path(__file__).resolve().parent.parent / "esphome" / "secrets.yaml"
SHOW = ("State", "Fault", "Last event", "Last rejected command", "3-phase OK", "Selector in AUTO",
        "Pump running", "Overload or E-STOP tripped", "Water flow", "Water total", "Zone 1 water owed",
        "P1 loop current", "P2 loop current", "Pressure before filter", "Pressure after filter")


def api_key():
    m = re.search(r'^irrigation_api_key:\s*"?([^"\s]+)"?', SECRETS.read_text(), re.M)
    if not m:
        sys.exit(f"irrigation_api_key not found in {SECRETS}")
    return m.group(1)


async def main(a):
    api = APIClient(a.host, 6053, None, noise_psk=api_key())
    await api.connect(login=True)
    try:
        entities, services = await api.list_entities_services()
        if a.cmd != "status":
            name = {"run": "run_zone", "runs": "run_zones", "stop": "stop_all",
                    "clear": "clear_fault", "dose": "dose"}[a.cmd]
            data = {"run": lambda: {"zone": int(a.values[0]), "litres": float(a.values[1])},
                    "runs": lambda: {"litres": [float(v) for v in a.values]},
                    "dose": lambda: {"kg": float(a.values[0]), "max_s": int(a.values[1])}}.get(a.cmd, dict)()
            svc = next(s for s in services if s.name == name)
            r = api.execute_service(svc, data)
            if inspect.isawaitable(r):
                await r
            print(f"sent {name} {data}")
        names = {e.key: e.name for e in entities}
        seen = {}
        api.subscribe_states(lambda s: seen.__setitem__(names.get(s.key, "?"), getattr(s, "state", None)))
        await asyncio.sleep(3)
        for n in SHOW:
            if n in seen:
                print(f"{n:28} {seen[n]}")
    finally:
        await api.disconnect()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["status", "run", "runs", "stop", "clear", "dose"])
    p.add_argument("values", nargs="*")
    p.add_argument("--host", default="irrigation.local")
    args = p.parse_args()
    need = {"run": 2, "runs": 6, "dose": 2}.get(args.cmd, 0)
    if len(args.values) != need:
        p.error(f"{args.cmd} takes {need} value(s)")
    asyncio.run(main(args))
