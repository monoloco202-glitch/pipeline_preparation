#!/usr/bin/env python3
import json
import re
import sys
import yaml
from pathlib import Path
from typing import Tuple

# =================================================
# UTILITAIRES
# =================================================
def load_json(path: Path) -> object:
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def extract_constraints(expr: str, var: str) -> list:
    pattern = rf"\b{var}\s*(=|≤|<|≥|>)\s*(\d+)\b"
    return re.findall(pattern, expr)

def remove_constraints(expr: str, var: str) -> str:
    expr = re.sub(rf"\b{var}\s*(=|≤|<|≥|>)\s*\d+\b\s*(∧\s*)?", "", expr)
    return expr.strip(" ∧")

# =================================================
# NORMALISATION INTERVALLE PHYSIQUE
# =================================================
def normalize_interval(expr: str, var: str) -> str:
    lowers = re.findall(rf"{var}\s*>\s*([A-Z0-9_]+)", expr)
    uppers = re.findall(rf"{var}\s*<\s*([A-Z0-9_]+)", expr)

    if not lowers and not uppers:
        return expr

    expr = re.sub(rf"{var}\s*>\s*[A-Z0-9_]+\s*(∧\s*)?", "", expr)
    expr = re.sub(rf"{var}\s*<\s*[A-Z0-9_]+\s*(∧\s*)?", "", expr)
    expr = expr.strip(" ∧")

    if lowers and uppers:
        interval = f"{lowers[-1]} < {var} < {uppers[-1]}"
    elif lowers:
        interval = f"{var} > {lowers[-1]}"
    else:
        interval = f"{var} < {uppers[-1]}"

    if expr:
        return f"{interval} ∧ {expr}"
    return interval

# =================================================
# RÉSOLUTION CLASSIFICATION (STRICTE)
# =================================================
def resolve_classification(expr: str, classdef: dict) -> str:
    var = classdef["variable"]
    base = classdef["base_variable"]
    classes = classdef["classes"]

    codes = sorted(c["code"] for c in classes)
    min_code, max_code = min(codes), max(codes)

    constraints = extract_constraints(expr, var)
    if not constraints:
        return expr

    low, high = min_code, max_code

    for op, val in constraints:
        k = int(val)
        if op == "=":
            low = max(low, k)
            high = min(high, k)
        elif op == ">":
            low = max(low, k + 1)
        elif op == "≥":
            low = max(low, k)
        elif op == "<":
            high = min(high, k - 1)
        elif op == "≤":
            high = min(high, k)

    if low > high:
        raise ValueError(
            f"Incohérence logique : intersection vide sur {var} dans '{expr}'"
        )

    lower_bound = None
    upper_bound = None

    if low > min_code:
        cond = classes[low]["condition"]
        lower_bound = cond.split("∧")[0].replace(f"{base} >", "").strip()

    if high < max_code:
        cond = classes[high]["condition"]
        upper_bound = cond.split("∧")[-1].replace(f"{base} <", "").strip()

    phys = []
    if lower_bound:
        phys.append(f"{base} > {lower_bound}")
    if upper_bound:
        phys.append(f"{base} < {upper_bound}")

    phys_expr = " ∧ ".join(phys)

    rest = remove_constraints(expr, var)

    if phys_expr and rest:
        expr = f"{phys_expr} ∧ {rest}"
    elif phys_expr:
        expr = phys_expr
    else:
        expr = rest

    expr = normalize_interval(expr, base)

    if "∨" in expr:
        raise ValueError(
            f"Union interdite détectée dans '{expr}' — erreur de classification"
        )

    return expr

# =================================================
# RÉSOLUTION DES CHEMINS
# =================================================
def resolve_paths(cfg: dict, pipeline_dir: Path, cwd: Path) -> Tuple[Path, Path, Path]:
    intermediate_file = pipeline_dir / cfg["paths"]["json_inputs"] / "variables_intermediaires.json"
    criteres_file = cwd / cfg["paths"]["output_json"]
    output_file = cwd / cfg["paths"]["output_json_resolus"]
    return intermediate_file, criteres_file, output_file

# =================================================
# MAIN
# =================================================
def main() -> None:
    pipeline_dir = Path(__file__).parents[1]
    config_path = pipeline_dir / "pipeline_preparation.yaml"
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    intermediate_file, criteres_file, output_file = resolve_paths(cfg, pipeline_dir, Path.cwd())

    criteres = load_json(criteres_file)
    inter = load_json(intermediate_file)

    if isinstance(inter, dict):
        inter = [inter]

    classifications = [v for v in inter if v.get("type") == "classification"]

    for item in criteres:
        expr = item.get("critere_mathematique", "")
        for classdef in classifications:
            expr = resolve_classification(expr, classdef)
        item["critere_mathematique"] = expr

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(criteres, f, indent=2, ensure_ascii=False)

    print("✅ Résolution terminée – intervalles NCUVE strictement normalisés")

if __name__ == "__main__":
    main()
