#!/usr/bin/env python3
"""
Mise en forme du fichier .dat
Version pilotée par pipeline_preparation.yaml (sans arguments CLI)

RÈGLES :
- ; manquant        → WARNING
- ligne trop longue → COUPURE
- IF / ENDIF faux   → COUPURE
"""

import re
import sys
import yaml
from pathlib import Path

INDENT = "    "  # 4 espaces
MAX_COLS = 80

RE_IF = re.compile(r"^\s*IF\s*\(", re.IGNORECASE)
RE_ELSE = re.compile(r"^\s*ELSE\b", re.IGNORECASE)
RE_ENDIF = re.compile(r"^\s*ENDIF\b", re.IGNORECASE)
RE_COMMENT = re.compile(r"^\s*\*")

# ==================================================
# Utils
# ==================================================

def clean_line(line: str) -> str:
    line = line.rstrip()
    if line.endswith(";"):
        line = line[:-1].rstrip() + ";"
    return line


def verify_and_clean(lines: list) -> tuple:
    count_if = 0
    count_endif = 0
    warnings = []
    cleaned = []

    for i, raw in enumerate(lines, start=1):
        line = raw.rstrip()

        if not line.strip():
            cleaned.append("")
            continue

        if RE_COMMENT.match(line):
            cleaned.append(line)
            continue

        if RE_IF.match(line):
            count_if += 1
        if RE_ENDIF.match(line):
            count_endif += 1

        if not line.strip().endswith(";"):
            warnings.append(f"Ligne {i}: point-virgule manquant")

        line = clean_line(line)

        if len(line) > MAX_COLS:
            print(f"❌ ERREUR BLOQUANTE :")
            print(f"   Ligne {i}: {len(line)} colonnes (max {MAX_COLS})")
            sys.exit(3)

        cleaned.append(line)

    if count_if != count_endif:
        print("❌ ERREUR BLOQUANTE :")
        print(f"   Structure IF/ENDIF incorrecte : {count_if} IF vs {count_endif} ENDIF")
        sys.exit(4)

    return cleaned, warnings


def indent_code(lines: list) -> list:
    level = 0
    out = []

    for raw in lines:
        line = raw.rstrip()

        if not line.strip():
            out.append("")
            continue

        if RE_COMMENT.match(line):
            out.append(line)
            continue

        if RE_ENDIF.match(line) or RE_ELSE.match(line):
            level = max(level - 1, 0)

        out.append(INDENT * level + line.strip())

        if RE_IF.match(line) or RE_ELSE.match(line):
            level += 1

    return out


# ==================================================
# MAIN
# ==================================================

def main() -> None:
    config_path = Path(__file__).parents[1] / "pipeline_preparation.yaml"
    if not config_path.exists():
        print("❌ pipeline_preparation.yaml introuvable")
        sys.exit(1)

    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    input_dat = cfg["files"]["dat_input"]
    output_dat = cfg["files"]["dat_output"]
    input_path = Path.cwd() / input_dat

    if not input_path.is_file():
        print(f"❌ fichier introuvable: {input_path}")
        sys.exit(2)

    output_path = Path.cwd() / output_dat

    with open(input_path, encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    cleaned, warnings = verify_and_clean(lines)

    if warnings:
        print("⚠️  WARNINGS :")
        for w in warnings:
            print("  -", w)

    indented = indent_code(cleaned)

    with open(output_path, "w", encoding="utf-8") as f:
        for line in indented:
            f.write(line + "\n")

    print(f"✅ Fichier généré : {output_path}")


if __name__ == "__main__":
    main()
