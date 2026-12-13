import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "esphome/tests/logic_test.cpp"
CXX = shutil.which("c++") or shutil.which("clang++") or shutil.which("g++")


@pytest.mark.skipif(CXX is None, reason="no C++ compiler on this machine")
def test_irrigation_logic(tmp_path):
    exe = tmp_path / "logic_test"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-o", str(exe), str(SRC)], check=True)
    result = subprocess.run([str(exe)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_bench_config_only_overrides_pressure_checks():
    bench = (ROOT / "esphome/irrigation-bench.yaml").read_text()
    assert 'pressure_checks: "false"' in bench
    farm = (ROOT / "esphome/irrigation.yaml").read_text()
    assert 'pressure_checks: "true"' in farm
