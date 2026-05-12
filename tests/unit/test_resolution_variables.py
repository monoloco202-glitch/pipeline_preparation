import pytest
from pathlib import Path

from resolution_variables import (
    resolve_paths,
    resolve_classification,
    normalize_interval,
    extract_constraints,
    remove_constraints,
)

CFG = {
    "paths": {
        "json_inputs": "json_inputs",
        "output_json": "keys_criteres_mathematiques.json",
        "output_json_resolus": "keys_criteres_mathematiques_resolus.json",
    }
}

CLASSDEF = {
    "variable": "ENCUVE",
    "base_variable": "NCUVE",
    "classes": [
        {"code": 0, "condition": "NCUVE < COTEBDC"},
        {"code": 1, "condition": "NCUVE > COTEBDC ∧ NCUVE < COTEBBC"},
        {"code": 2, "condition": "NCUVE > COTEBBC ∧ NCUVE < COTEBC"},
        {"code": 3, "condition": "NCUVE > COTEBC ∧ NCUVE < COTEHBC"},
        {"code": 4, "condition": "NCUVE > COTEHBC ∧ NCUVE < COTESDD"},
        {"code": 5, "condition": "NCUVE > COTESDD"},
    ],
}


class TestResolvePaths:
    def test_intermediate_in_pipeline_dir(self, tmp_path):
        pipeline_dir = tmp_path / "pipeline"
        cwd = tmp_path / "transitoire"
        intermediate, _, _ = resolve_paths(CFG, pipeline_dir, cwd)
        assert intermediate == pipeline_dir / "json_inputs" / "variables_intermediaires.json"

    def test_criteres_in_cwd(self, tmp_path):
        pipeline_dir = tmp_path / "pipeline"
        cwd = tmp_path / "transitoire"
        _, criteres, _ = resolve_paths(CFG, pipeline_dir, cwd)
        assert criteres == cwd / "keys_criteres_mathematiques.json"

    def test_output_in_cwd(self, tmp_path):
        pipeline_dir = tmp_path / "pipeline"
        cwd = tmp_path / "transitoire"
        _, _, output = resolve_paths(CFG, pipeline_dir, cwd)
        assert output == cwd / "keys_criteres_mathematiques_resolus.json"

    def test_intermediate_not_under_cwd(self, tmp_path):
        pipeline_dir = tmp_path / "pipeline"
        cwd = tmp_path / "transitoire"
        intermediate, _, _ = resolve_paths(CFG, pipeline_dir, cwd)
        assert not str(intermediate).startswith(str(cwd))

    def test_criteres_not_under_pipeline_dir(self, tmp_path):
        pipeline_dir = tmp_path / "pipeline"
        cwd = tmp_path / "transitoire"
        _, criteres, _ = resolve_paths(CFG, pipeline_dir, cwd)
        assert not str(criteres).startswith(str(pipeline_dir))

    def test_different_config_values(self, tmp_path):
        cfg = {
            "paths": {
                "json_inputs": "inputs",
                "output_json": "out.json",
                "output_json_resolus": "out_resolus.json",
            }
        }
        pipeline_dir = tmp_path / "p"
        cwd = tmp_path / "t"
        intermediate, criteres, output = resolve_paths(cfg, pipeline_dir, cwd)
        assert intermediate == pipeline_dir / "inputs" / "variables_intermediaires.json"
        assert criteres == cwd / "out.json"
        assert output == cwd / "out_resolus.json"


class TestResolveClassification:
    def test_no_constraint_unchanged(self):
        result = resolve_classification("DTSAT > 0", CLASSDEF)
        assert result == "DTSAT > 0"

    def test_empty_expr_unchanged(self):
        result = resolve_classification("", CLASSDEF)
        assert result == ""

    def test_eq_constraint_produces_physical_bounds(self):
        result = resolve_classification("ENCUVE = 2", CLASSDEF)
        assert "COTEBBC" in result
        assert "COTEBC" in result

    def test_empty_intersection_raises(self):
        with pytest.raises(ValueError, match="Incohérence"):
            resolve_classification("ENCUVE > 4 ∧ ENCUVE < 2", CLASSDEF)

    def test_gt_constraint_expands_lower_bound(self):
        result = resolve_classification("ENCUVE > 1", CLASSDEF)
        assert "COTEBBC" in result or "COTEBC" in result


class TestNormalizeInterval:
    def test_both_bounds(self):
        result = normalize_interval("NCUVE > A ∧ NCUVE < B", "NCUVE")
        assert "A < NCUVE < B" in result

    def test_lower_only(self):
        result = normalize_interval("NCUVE > A", "NCUVE")
        assert result == "NCUVE > A"

    def test_upper_only(self):
        result = normalize_interval("NCUVE < B", "NCUVE")
        assert result == "NCUVE < B"

    def test_no_bounds_unchanged(self):
        result = normalize_interval("DTSAT > 0", "NCUVE")
        assert result == "DTSAT > 0"


class TestExtractConstraints:
    def test_eq(self):
        result = extract_constraints("ENCUVE = 2", "ENCUVE")
        assert ("=", "2") in result

    def test_gt(self):
        result = extract_constraints("ENCUVE > 3", "ENCUVE")
        assert (">", "3") in result

    def test_le(self):
        result = extract_constraints("ENCUVE ≤ 4", "ENCUVE")
        assert ("≤", "4") in result

    def test_no_match(self):
        result = extract_constraints("DTSAT > 0", "ENCUVE")
        assert result == []

    def test_multiple_constraints(self):
        result = extract_constraints("ENCUVE > 1 ∧ ENCUVE < 3", "ENCUVE")
        assert len(result) == 2


class TestRemoveConstraints:
    def test_removes_eq(self):
        result = remove_constraints("ENCUVE = 2", "ENCUVE")
        assert "ENCUVE" not in result

    def test_keeps_other_vars(self):
        result = remove_constraints("ENCUVE = 2 ∧ DTSAT > 0", "ENCUVE")
        assert "DTSAT" in result

    def test_empty_expr(self):
        result = remove_constraints("", "ENCUVE")
        assert result == ""
