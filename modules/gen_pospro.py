#!/usr/bin/env python3
"""
Génération de pospro_calcul.dat depuis les déclarations XUSER du .dat
"""

import re
import sys
import logging
from pathlib import Path
from typing import NamedTuple, List
import yaml

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

RE_XUSER = re.compile(
    r"^\s*XUSER\s+(\w+)\s+(\d+)\s*;?\s*$",
    re.IGNORECASE,
)


class XuserEntry(NamedTuple):
    name: str
    index: int


def load_config(config_path: Path) -> dict:
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_xuser_lines(lines: List[str]) -> List[XuserEntry]:
    entries: List[XuserEntry] = []
    for line in lines:
        m = RE_XUSER.match(line)
        if m:
            entries.append(XuserEntry(name=m.group(1).upper(), index=int(m.group(2))))

    if not entries:
        sys.exit("❌ Aucune déclaration XUSER trouvée dans le fichier .dat")

    indices = [e.index for e in entries]
    if len(indices) != len(set(indices)):
        dupes = sorted({i for i in indices if indices.count(i) > 1})
        sys.exit(f"❌ Index XUSER dupliqués : {dupes}")

    names = [e.name for e in entries]
    if len(names) != len(set(names)):
        dupes = sorted({n for n in names if names.count(n) > 1})
        sys.exit(f"❌ Noms XUSER dupliqués : {dupes}")

    return sorted(entries, key=lambda e: e.index)


def generate_pospro_lines(entries: List[XuserEntry]) -> List[str]:
    return [f"{e.name} = CHRONO XUSER {e.index} ;" for e in entries]


def write_pospro_file(
    output_path: Path,
    lines: List[str],
    header: str,
    footer: str,
) -> None:
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(header)
        for line in lines:
            f.write(line + "\n")
        f.write(footer)


def main() -> None:
    pipeline_dir = Path(__file__).parents[1]
    config_path = pipeline_dir / "pipeline_preparation.yaml"

    if not config_path.exists():
        sys.exit(f"❌ pipeline_preparation.yaml introuvable : {config_path}")

    cfg = load_config(config_path)

    cwd = Path.cwd()
    dat_path = cwd / cfg["files"]["dat_output"]
    output_path = cwd / cfg["files"]["pospro_output"]

    if not dat_path.is_file():
        sys.exit(f"❌ Fichier .dat introuvable : {dat_path}")

    with open(dat_path, encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    entries = parse_xuser_lines(lines)
    log.info("Trouvé %d déclaration(s) XUSER", len(entries))

    pospro_lines = generate_pospro_lines(entries)

    header: str = cfg["pospro"]["header"]
    footer: str = cfg["pospro"]["footer"]

    write_pospro_file(output_path, pospro_lines, header, footer)
    log.info("✅ Généré : %s", output_path.name)


if __name__ == "__main__":
    main()
