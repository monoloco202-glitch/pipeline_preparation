import pytest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import yaml

import pipeline_preparation
from pipeline_preparation import load_config, validate_workdir, run_step


class TestLoadConfig:
    def test_valid_yaml(self, tmp_path):
        cfg_file = tmp_path / "pipeline_preparation.yaml"
        cfg_file.write_text("project:\n  name: test\n", encoding="utf-8")
        result = load_config(cfg_file)
        assert result["project"]["name"] == "test"

    def test_returns_dict(self, tmp_path):
        cfg_file = tmp_path / "pipeline_preparation.yaml"
        cfg_file.write_text("key: value\n", encoding="utf-8")
        result = load_config(cfg_file)
        assert isinstance(result, dict)

    def test_file_not_found(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_config(tmp_path / "nonexistent.yaml")

    def test_loads_steps(self, tmp_path):
        content = "steps:\n  - name: s1\n    script: s1.py\n"
        cfg_file = tmp_path / "pipeline_preparation.yaml"
        cfg_file.write_text(content, encoding="utf-8")
        result = load_config(cfg_file)
        assert result["steps"][0]["name"] == "s1"


class TestValidateWorkdir:
    def test_existing_subdir_returns_path(self, tmp_path):
        (tmp_path / "transitoire").mkdir()
        result = validate_workdir("transitoire", cwd=tmp_path)
        assert result == tmp_path / "transitoire"

    def test_missing_subdir_exits(self, tmp_path):
        with pytest.raises(SystemExit):
            validate_workdir("transitoire", cwd=tmp_path)

    def test_returned_path_is_directory(self, tmp_path):
        (tmp_path / "transitoire").mkdir()
        result = validate_workdir("transitoire", cwd=tmp_path)
        assert result.is_dir()

    def test_uses_path_cwd_when_no_cwd_arg(self, tmp_path, monkeypatch):
        (tmp_path / "transitoire").mkdir()
        monkeypatch.chdir(tmp_path)
        result = validate_workdir("transitoire")
        assert result == tmp_path / "transitoire"

    def test_exit_message_mentions_workdir(self, tmp_path):
        with pytest.raises(SystemExit) as exc_info:
            validate_workdir("transitoire", cwd=tmp_path)
        assert "transitoire" in str(exc_info.value)

    def test_custom_workdir_name(self, tmp_path):
        (tmp_path / "workdir").mkdir()
        result = validate_workdir("workdir", cwd=tmp_path)
        assert result == tmp_path / "workdir"


class TestRunStep:
    def _make_step(self, name: str = "test", script: str = "script.py") -> dict:
        return {"name": name, "script": script, "description": "test step"}

    def _make_modules_dir(self, tmp_path: Path, scripts: list = None) -> Path:
        modules_dir = tmp_path / "modules"
        modules_dir.mkdir()
        for s in (scripts or ["script.py"]):
            (modules_dir / s).write_text("", encoding="utf-8")
        return modules_dir

    def test_dry_run_no_subprocess(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        with patch("subprocess.run") as mock_run:
            result = run_step(step, modules_dir, tmp_path, dry_run=True)
        mock_run.assert_not_called()
        assert result is True

    def test_dry_run_returns_true(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        with patch("subprocess.run"):
            result = run_step(step, modules_dir, tmp_path, dry_run=True)
        assert result is True

    def test_subprocess_cwd_is_working_dir(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        working_dir = tmp_path / "transitoire"
        working_dir.mkdir()
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch("subprocess.run", return_value=mock_result) as mock_run:
            run_step(step, modules_dir, working_dir, dry_run=False)
        assert mock_run.call_args.kwargs["cwd"] == working_dir

    def test_subprocess_uses_sys_executable(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch("subprocess.run", return_value=mock_result) as mock_run:
            run_step(step, modules_dir, tmp_path, dry_run=False)
        cmd = mock_run.call_args.args[0]
        assert cmd[0] == sys.executable

    def test_returns_true_on_zero_returncode(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        mock_result = MagicMock(returncode=0, stdout="ok", stderr="")
        with patch("subprocess.run", return_value=mock_result):
            result = run_step(step, modules_dir, tmp_path, dry_run=False)
        assert result is True

    def test_returns_false_on_nonzero_returncode(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        mock_result = MagicMock(returncode=1, stdout="", stderr="error")
        with patch("subprocess.run", return_value=mock_result):
            result = run_step(step, modules_dir, tmp_path, dry_run=False)
        assert result is False

    def test_missing_script_returns_false(self, tmp_path):
        step = self._make_step(script="missing.py")
        modules_dir = self._make_modules_dir(tmp_path, scripts=[])
        with patch("subprocess.run") as mock_run:
            result = run_step(step, modules_dir, tmp_path, dry_run=False)
        mock_run.assert_not_called()
        assert result is False

    def test_capture_output_is_true(self, tmp_path):
        step = self._make_step()
        modules_dir = self._make_modules_dir(tmp_path)
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch("subprocess.run", return_value=mock_result) as mock_run:
            run_step(step, modules_dir, tmp_path, dry_run=False)
        assert mock_run.call_args.kwargs.get("capture_output") is True
