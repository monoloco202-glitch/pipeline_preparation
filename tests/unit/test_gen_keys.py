import pytest
import json
from pathlib import Path

from gen_keys import load_summary_texts


class TestLoadSummaryTexts:
    def test_basic(self, tmp_path):
        f = tmp_path / "summary.json"
        f.write_text(json.dumps([{"key": "KI0001", "texte": "Rupture de gaine"}]), encoding="utf-8")
        result = load_summary_texts(f)
        assert result == {"KI0001": "Rupture de gaine"}

    def test_empty_texte(self, tmp_path):
        f = tmp_path / "summary.json"
        f.write_text(json.dumps([{"key": "KI0001", "texte": ""}]), encoding="utf-8")
        result = load_summary_texts(f)
        assert result["KI0001"] == ""

    def test_multiple_entries(self, tmp_path):
        data = [
            {"key": "KI0001", "texte": "First"},
            {"key": "KI0002", "texte": "Second"},
            {"key": "KR0101", "texte": "Third"},
        ]
        f = tmp_path / "summary.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        result = load_summary_texts(f)
        assert len(result) == 3
        assert result["KI0001"] == "First"
        assert result["KR0101"] == "Third"

    def test_returns_dict(self, tmp_path):
        f = tmp_path / "summary.json"
        f.write_text(json.dumps([{"key": "KI0001", "texte": "x"}]), encoding="utf-8")
        result = load_summary_texts(f)
        assert isinstance(result, dict)

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_summary_texts(Path("/nonexistent/summary.json"))

    def test_invalid_json_raises(self, tmp_path):
        f = tmp_path / "summary.json"
        f.write_text("not valid json {{", encoding="utf-8")
        with pytest.raises(json.JSONDecodeError):
            load_summary_texts(f)

    def test_old_pipe_format_raises(self, tmp_path):
        f = tmp_path / "summary.json"
        f.write_text("KI0001|col2|col3|col4|Description\n", encoding="utf-8")
        with pytest.raises(json.JSONDecodeError):
            load_summary_texts(f)

    def test_key_used_as_dict_key(self, tmp_path):
        data = [{"key": "KR0201", "texte": "Desc"}]
        f = tmp_path / "summary.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        result = load_summary_texts(f)
        assert "KR0201" in result

    def test_texte_used_as_dict_value(self, tmp_path):
        data = [{"key": "KI0003", "texte": "Ma description"}]
        f = tmp_path / "summary.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        result = load_summary_texts(f)
        assert result["KI0003"] == "Ma description"
