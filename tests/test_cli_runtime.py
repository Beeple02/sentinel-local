import copy
import subprocess
import sys

from sentinel.config import DEFAULT, load, validate
from sentinel.ui.minimal_hud import MinimalHUD


def test_config_load_does_not_mutate_default(tmp_path):
    config_path = tmp_path / "empty.toml"
    config_path.write_text("", encoding="utf8")
    expected_pois = copy.deepcopy(DEFAULT["pois"])

    config = load(config_path)
    config["pois"].append({"name": "mutated", "position": [1, 2]})

    assert DEFAULT["pois"] == expected_pois
    assert load(config_path)["pois"] == expected_pois


def test_openvino_device_has_default_value():
    assert DEFAULT["openvino_device"] == "AUTO"
    assert validate(copy.deepcopy(DEFAULT))["openvino_device"] == "AUTO"


def test_minimal_hud_exposes_mode_and_sweep_state():
    hud = MinimalHUD()
    assert hud.mode == "DAY"
    assert hud.sweep_enabled is False
    hud.mode = "NIGHT"
    assert hud.mode == "NIGHT"


def test_node_role_with_minimal_hud_runs_headless(tmp_path):
    config_path = tmp_path / "node.toml"
    data_dir = (tmp_path / "data").as_posix()
    config_path.write_text(
        'source = "synthetic"\n'
        "width = 320\n"
        "height = 180\n"
        "minimal_hud = true\n"
        'console_endpoint = "tcp://127.0.0.1:*"\n'
        'command_endpoint = "tcp://127.0.0.1:*"\n'
        f'data_dir = "{data_dir}"\n',
        encoding="utf8",
    )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "sentinel.cli",
            "run",
            "--role",
            "node",
            "--config",
            str(config_path),
            "--headless",
            "--frames",
            "2",
            "--no-record",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stderr
