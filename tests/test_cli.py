import json
from pathlib import Path
import subprocess
import sys

import pytest

from sponsorgraph.cli import main


@pytest.mark.parametrize(("arguments", "key"), [
    (["validate", "{path}"], "records"),
    (["connect", "{path}", "demo", "river-copy"], "paths"),
    (["rank", "{path}", "demo", "--draws", "30", "--utility-scenario", "high"], "robustness"),
    (["research", "{path}", "demo", "--top-k", "2"], "priorities"),
])
def test_cli_reports_json(arguments, key, source_file, capsys):
    args = [part.format(path=source_file) for part in arguments]
    assert main(args) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["dataset_kind"] == "synthetic"
    assert key in payload
    if key == "paths":
        assert payload["organization"] == "river"
    if key == "robustness":
        assert payload["robustness"]["utility_scenario"] == "high"


def test_cli_clean_error(source_file, capsys):
    with pytest.raises(SystemExit, match="2"):
        main(["rank", str(source_file), "missing"])
    captured = capsys.readouterr()
    assert "unknown campaign" in captured.err
    assert not captured.out


def test_cli_pilot_smoke():
    pilot = Path(__file__).resolve().parents[1] / "examples" / "innovateatl-pilot.json"
    command = [sys.executable, "-m", "sponsorgraph.cli"]
    validation = subprocess.check_output([*command, "validate", str(pilot)], text=True)
    assert json.loads(validation)["records"]["outcomes"] == 0
    rank = subprocess.check_output([*command, "rank", str(pilot), "innovateatl", "--draws", "15"], text=True)
    assert {row["organization"] for row in json.loads(rank)["prospects"]} == {"delta", "georgia-power"}
