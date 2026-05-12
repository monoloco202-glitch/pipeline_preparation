#!/usr/bin/env python3
"""
Pipeline de préparation des données N4_TRANS
Orchestrateur principal piloté par pipeline_preparation.yaml
"""

import sys
import logging
import argparse
import subprocess
from pathlib import Path
from typing import Optional
import yaml

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    level=logging.INFO,
)
log = logging.getLogger(__name__)


def load_config(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate_workdir(local_workdir: str, cwd: Optional[Path] = None) -> Path:
    if cwd is None:
        cwd = Path.cwd()
    working_dir = cwd / local_workdir
    if not working_dir.is_dir():
        sys.exit(
            f"❌ Subdirectorio '{local_workdir}' non trouvé dans {cwd}\n"
            f"   Lancer depuis le répertoire parent de '{local_workdir}'"
        )
    return working_dir


def run_step(
    step: dict,
    modules_dir: Path,
    working_dir: Path,
    dry_run: bool,
) -> bool:
    name = step["name"]
    script = step["script"]
    description = step.get("description", "")
    script_path = modules_dir / script

    if not script_path.exists():
        log.error("Script introuvable : %s", script_path)
        return False

    log.info("▶ [%s] %s", name, description)

    if dry_run:
        log.info("  (dry-run) %s", script_path.name)
        return True

    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=working_dir,
        capture_output=True,
        text=True,
    )

    if result.stdout:
        for line in result.stdout.splitlines():
            log.info("  %s", line)
    if result.stderr:
        for line in result.stderr.splitlines():
            log.warning("  %s", line)

    if result.returncode != 0:
        log.error("❌ [%s] échoué (code %d)", name, result.returncode)
        return False

    log.info("✅ [%s] terminé", name)
    return True


def print_summary(results: list) -> None:
    log.info("=== RÉSUMÉ ===")
    for name, ok in results:
        log.info("  %s %s", "✅" if ok else "❌", name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline de préparation N4_TRANS")
    parser.add_argument("--dry-run", action="store_true", help="Affiche les étapes sans exécuter")
    args = parser.parse_args()

    config_path = Path(__file__).parent / "pipeline_preparation.yaml"
    cfg = load_config(config_path)

    local_workdir = cfg["project"]["local_workdir"]
    working_dir = validate_workdir(local_workdir)

    pipeline_dir = Path(__file__).parent
    modules_dir = pipeline_dir / cfg["paths"]["modules_dir"]
    if not modules_dir.exists():
        sys.exit(f"❌ Dossier modules introuvable : {modules_dir}")

    steps = cfg["steps"]
    results: list = []

    for step in steps:
        success = run_step(step, modules_dir, working_dir, dry_run=args.dry_run)
        results.append((step["name"], success))
        if not success and not args.dry_run:
            print_summary(results)
            sys.exit(f"❌ Pipeline arrêtée au step '{step['name']}'")

    print_summary(results)

    if all(ok for _, ok in results):
        log.info("✅ PIPELINE TERMINÉE AVEC SUCCÈS")
    else:
        sys.exit("❌ PIPELINE TERMINÉE AVEC ERREURS")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\n⛔ Interruption utilisateur")
