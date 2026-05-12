"""
Tests d'intégration : exécution des modules comme sous-processus.
Les modules utilisent le vrai pipeline_preparation.yaml du répertoire source.
"""

import subprocess
import sys
import json
from pathlib import Path
import pytest

PIPELINE_DIR = Path(__file__).parents[2]
MODULES_DIR = PIPELINE_DIR / "modules"

# .dat minimal valide avec XUSER et BLOC 7 / KI
SAMPLE_DAT = """\
* Fichier test N4_TRANS.dat
DEBUT ;
VAR1 = 1.0 ;

BLOC 7 ;
IF (ENCUVE _EQ_ 2) ;
MESSAGE 'KI0001' ;
ENDIF ;

XUSER XNIVPP 1 ;
XUSER PPRESBAR 2 ;
xuser dtsat 3 ;
XUSER NCUVE 4 ;
XUSER TRICMAX 5 ;

FIN ;
"""

# .dat avec une ligne > 80 chars (bloque mise_en_forme)
LONG_LINE_DAT = """\
* test
THIS_IS_A_VERY_VERY_VERY_VERY_VERY_VERY_VERY_VERY_VERY_LONG_VAR = 1.0 ;
"""


def run_module(name: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(MODULES_DIR / name)],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def run_pipeline(parent: Path, extra_args: list = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(PIPELINE_DIR / "pipeline_preparation.py")]
    if extra_args:
        cmd.extend(extra_args)
    return subprocess.run(cmd, cwd=parent, capture_output=True, text=True)


def setup_transitoire(tmp_path: Path, dat_content: str = SAMPLE_DAT) -> tuple:
    parent = tmp_path
    transitoire = parent / "transitoire"
    transitoire.mkdir()
    (transitoire / "N4_TRANS.dat").write_text(dat_content, encoding="utf-8")
    return parent, transitoire


# ==================================================
# gen_pospro.py
# ==================================================

class TestGenPosproIntegration:
    def test_generates_pospro_calcul_dat(self, tmp_path):
        _, transitoire = setup_transitoire(tmp_path)
        result = run_module("gen_pospro.py", cwd=transitoire)
        assert result.returncode == 0, result.stderr
        assert (transitoire / "pospro_calcul.dat").exists()

    def test_output_contains_all_xuser(self, tmp_path):
        _, transitoire = setup_transitoire(tmp_path)
        run_module("gen_pospro.py", cwd=transitoire)
        content = (transitoire / "pospro_calcul.dat").read_text(encoding="utf-8")
        assert "XNIVPP = CHRONO XUSER 1 ;" in content
        assert "PPRESBAR = CHRONO XUSER 2 ;" in content
        assert "DTSAT = CHRONO XUSER 3 ;" in content
        assert "NCUVE = CHRONO XUSER 4 ;" in content
        assert "TRICMAX = CHRONO XUSER 5 ;" in content

    def test_output_has_header(self, tmp_path):
        _, transitoire = setup_transitoire(tmp_path)
        run_module("gen_pospro.py", cwd=transitoire)
        content = (transitoire / "pospro_calcul.dat").read_text(encoding="utf-8")
        assert "READ RESULT 21" in content

    def test_output_has_footer(self, tmp_path):
        _, transitoire = setup_transitoire(tmp_path)
        run_module("gen_pospro.py", cwd=transitoire)
        content = (transitoire / "pospro_calcul.dat").read_text(encoding="utf-8")
        assert "GNUPLOT ALL" in content

    def test_lines_sorted_by_index(self, tmp_path):
        dat = "XUSER C 3 ;\nXUSER A 1 ;\nXUSER B 2 ;\n"
        _, transitoire = setup_transitoire(tmp_path, dat)
        run_module("gen_pospro.py", cwd=transitoire)
        content = (transitoire / "pospro_calcul.dat").read_text(encoding="utf-8")
        xuser_lines = [l for l in content.splitlines() if "CHRONO XUSER" in l]
        assert xuser_lines[0].startswith("A")
        assert xuser_lines[1].startswith("B")
        assert xuser_lines[2].startswith("C")

    def test_lowercase_xuser_name_uppercased(self, tmp_path):
        dat = "xuser myvar 1 ;\n"
        _, transitoire = setup_transitoire(tmp_path, dat)
        run_module("gen_pospro.py", cwd=transitoire)
        content = (transitoire / "pospro_calcul.dat").read_text(encoding="utf-8")
        assert "MYVAR = CHRONO XUSER 1 ;" in content

    def test_exits_nonzero_no_xuser(self, tmp_path):
        _, transitoire = setup_transitoire(tmp_path, "* no XUSER here\n")
        result = run_module("gen_pospro.py", cwd=transitoire)
        assert result.returncode != 0

    def test_exits_nonzero_missing_dat(self, tmp_path):
        transitoire = tmp_path / "transitoire"
        transitoire.mkdir()
        result = run_module("gen_pospro.py", cwd=transitoire)
        assert result.returncode != 0

    def test_exits_nonzero_duplicate_index(self, tmp_path):
        dat = "XUSER A 1 ;\nXUSER B 1 ;\n"
        _, transitoire = setup_transitoire(tmp_path, dat)
        result = run_module("gen_pospro.py", cwd=transitoire)
        assert result.returncode != 0

    def test_exits_nonzero_duplicate_name(self, tmp_path):
        dat = "XUSER A 1 ;\nXUSER A 2 ;\n"
        _, transitoire = setup_transitoire(tmp_path, dat)
        result = run_module("gen_pospro.py", cwd=transitoire)
        assert result.returncode != 0


# ==================================================
# pipeline_preparation.py
# ==================================================

class TestPipelinePreparationIntegration:
    def test_dry_run_exits_zero(self, tmp_path):
        parent, _ = setup_transitoire(tmp_path)
        result = run_pipeline(parent, ["--dry-run"])
        assert result.returncode == 0, result.stderr + result.stdout

    def test_dry_run_no_new_files_in_transitoire(self, tmp_path):
        parent, transitoire = setup_transitoire(tmp_path)
        files_before = set(p.name for p in transitoire.iterdir())
        run_pipeline(parent, ["--dry-run"])
        files_after = set(p.name for p in transitoire.iterdir())
        assert files_before == files_after

    def test_dry_run_prints_all_step_names(self, tmp_path):
        parent, _ = setup_transitoire(tmp_path)
        result = run_pipeline(parent, ["--dry-run"])
        output = result.stdout + result.stderr
        assert "mise_en_forme" in output
        assert "gen_keys" in output
        assert "resolution_variables" in output
        assert "gen_pospro" in output

    def test_aborts_if_transitoire_missing(self, tmp_path):
        result = run_pipeline(tmp_path)
        assert result.returncode != 0

    def test_error_message_mentions_transitoire(self, tmp_path):
        result = run_pipeline(tmp_path)
        combined = result.stdout + result.stderr
        assert "transitoire" in combined

    def test_aborts_on_step_failure_no_subsequent_output(self, tmp_path):
        parent, transitoire = setup_transitoire(tmp_path, LONG_LINE_DAT)
        run_pipeline(parent)
        # mise_en_forme fails → gen_keys output must NOT exist
        assert not (transitoire / "keys_criteres_mathematiques.json").exists()

    def test_step_failure_nonzero_exit(self, tmp_path):
        parent, _ = setup_transitoire(tmp_path, LONG_LINE_DAT)
        result = run_pipeline(parent)
        assert result.returncode != 0
