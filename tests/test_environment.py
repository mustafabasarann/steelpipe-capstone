import subprocess
import sys

import pytest

from steelpipe import environment
from steelpipe.cli import main


def test_env_command_succeeds_when_everything_is_installed(capsys):
    assert main(["env"]) == 0
    assert "scikit-learn" in capsys.readouterr().out


def test_env_command_fails_when_a_package_is_missing(monkeypatch, capsys):
    monkeypatch.setattr(environment, "RUNTIME_PACKAGES", ("not-a-real-package",))
    assert main(["env"]) == 1
    assert "MISSING" in capsys.readouterr().out


def test_command_is_required():
    with pytest.raises(SystemExit):
        main([])


def test_module_entry_point_prints_versions():
    result = subprocess.run(
        [sys.executable, "-m", "steelpipe", "env"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0
    assert "xgboost" in result.stdout
