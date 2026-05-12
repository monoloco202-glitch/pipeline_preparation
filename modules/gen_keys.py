#!/usr/bin/env python3
"""
Génération des clés KI / KR et de leurs critères mathématiques
Script pipeline‑native, piloté par pipeline_preparation.yaml
Sortie :
  keys_criteres_mathematiques.json
"""

import re
import json
import sys
import yaml
from pathlib import Path

# =================================================
# REGEX
# =================================================

RE_KEY = re.compile(r"MESSAGE\s+['\"]\s*(K[IR]\d{4})\s*['\"]", re.IGNORECASE)
RE_IF = re.compile(r"^\s*IF\s*\((.*?)\)\s*;", re.IGNORECASE)
RE_ELSE = re.compile(r"^\s*ELSE\b", re.IGNORECASE)
RE_ENDIF = re.compile(r"^\s*ENDIF\b", re.IGNORECASE)
RE_BLOC7 = re.compile(r"BLOC\s*7", re.IGNORECASE)

# =================================================
# CHARGEMENTS JSON
# =================================================

def load_variable_types(filename: Path) -> dict:
    with open(filename, encoding="utf-8") as f:
        data = json.load(f)
    return {
        item["variable"]: item.get("type_de_valeur", "").strip()
        for item in data if "variable" in item
    }

def load_variable_metadata(filename: Path) -> dict:
    with open(filename, encoding="utf-8") as f:
        data = json.load(f)

    meta = {}
    for item in data:
        var = item.get("variable")
        val = item.get("valeur")
        if not var or val in ("", None):
            continue
        meta[var] = {
            "valeur": val,
            "quantite": item.get("quantite"),
            "unite": item.get("unité"),
            "unite_edf": item.get("unité_edf", item.get("unité"))
        }
    return meta

def load_conversions(filename: Path) -> dict:
    with open(filename, encoding="utf-8") as f:
        return json.load(f)

def load_summary_texts(filename: Path) -> dict:
    with open(filename, encoding="utf-8") as f:
        data = json.load(f)
    return {item["key"]: item["texte"] for item in data}

# =================================================
# LOGIQUE METIER
# =================================================

def normalize_condition(cond: str) -> str:
    cond = cond.replace("(", "").replace(")", "")
    mapping = {
        "_EQ_": "=",
        "_NE_": "≠",
        "_LT_": "<",
        "_LE_": "≤",
        "_GT_": ">",
        "_GE_": "≥",
        "_AND_": "∧",
        "_OR_": "∨",
    }
    for k, v in mapping.items():
        cond = cond.replace(k, f" {v} ")
    return " ".join(cond.split())

def negate_condition(cond: str) -> str:
    return (
        cond.replace("_EQ_", "_NE_")
            .replace("_NE_", "_EQ_")
            .replace("_LT_", "_GE_")
            .replace("_LE_", "_GT_")
            .replace("_GT_", "_LE_")
            .replace("_GE_", "_LT_")
    )

def condition_only_time_or_flags(cond: str, var_types: dict, var_meta: dict) -> bool:
    vars_ = re.findall(r"\b[A-Z][A-Z0-9_]*\b", cond)
    for v in vars_:
        if var_types.get(v) in ("flag_conduite", "instant"):
            continue
        if var_meta.get(v, {}).get("quantite") == "temps":
            continue
        return False
    return True

def convert_value(val: float, quantite: str, unite_src: str, unite_dst: str, conversions: dict) -> float:
    if unite_src == unite_dst:
        return val
    try:
        rule = conversions[quantite][unite_src][unite_dst]
        return val * rule.get("facteur", 1) + rule.get("offset", 0)
    except KeyError:
        return val

def substitute_values(expr: str, var_meta: dict, conversions: dict) -> str:
    if not expr:
        return expr

    def repl(match):
        var = match.group(0)
        if var not in var_meta:
            return var

        info = var_meta[var]
        raw_val = info.get("valeur")

        try:
            val = float(raw_val)
        except Exception:
            return str(raw_val)

        quantite = info.get("quantite")
        unite_src = info.get("unite")
        unite_dst = info.get("unite_edf")

        if quantite and unite_src and unite_dst:
            val = convert_value(val, quantite, unite_src, unite_dst, conversions)

        val = round(val)
        return f"{val} {unite_dst}" if unite_dst else str(val)

    return re.sub(r"\b[A-Z][A-Z0-9_]*\b", repl, expr)

# =================================================
# MAIN
# =================================================

def main() -> None:
    cwd = Path.cwd()
    if cwd.name.lower() != "transitoire":
        sys.exit("❌ Exécuter ce script dans le dossier 'transitoire'")

    pipeline_dir = Path(__file__).parents[1]
    pipeline_yaml = pipeline_dir / "pipeline_preparation.yaml"
    if not pipeline_yaml.exists():
        sys.exit("❌ pipeline_preparation.yaml introuvable")

    with open(pipeline_yaml, "r") as f:
        cfg = yaml.safe_load(f)

    json_dir = pipeline_dir / cfg["paths"]["json_inputs"]
    dat_file = cwd / cfg["files"]["dat_output"]
    output_json = cwd / cfg["paths"]["output_json"]

    vars_file = json_dir / "variables.json"
    conv_file = json_dir / "conversion.json"
    summary_file = json_dir / "summary.json"

    for f in [dat_file, vars_file, conv_file, summary_file]:
        if not f.is_file():
            sys.exit(f"❌ Fichier manquant : {f}")

    var_types = load_variable_types(vars_file)
    var_meta = load_variable_metadata(vars_file)
    conversions = load_conversions(conv_file)
    summary_texts = load_summary_texts(summary_file)

    with open(dat_file, encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    results = []
    if_stack = []
    in_logic_zone = False

    for line in lines:
        if RE_BLOC7.search(line):
            in_logic_zone = True
            if_stack = []
            continue

        if in_logic_zone:
            m = RE_IF.match(line)
            if m:
                if_stack.append({"cond": m.group(1), "branch": "IF"})
                continue

            if RE_ELSE.match(line) and if_stack:
                if_stack[-1]["branch"] = "ELSE"
                continue

            if RE_ENDIF.match(line) and if_stack:
                if_stack.pop()
                continue

        m = RE_KEY.search(line)
        if not m:
            continue

        key = m.group(1)

        criteres = []
        for lvl in reversed(if_stack):
            cond = lvl["cond"]
            if lvl["branch"] == "ELSE":
                cond = negate_condition(cond)
            if not condition_only_time_or_flags(cond, var_types, var_meta):
                criteres.append(normalize_condition(cond))
            break

        expr = substitute_values(" ∧ ".join(reversed(criteres)), var_meta, conversions)

        results.append({
            "key": key,
            "texte": summary_texts.get(key, ""),
            "critere_mathematique": expr
        })

    # =================================================
    # STRUCTURATION KI / KR
    # =================================================

    ki_entries = []
    kr_groups = {}

    for item in results:
        key = item["key"]

        if key.startswith("KI"):
            ki_entries.append({
                "key": key,
                "texte": item["texte"],
                "critere_mathematique": item["critere_mathematique"],
                "instant": ""
            })

        elif key.startswith("KR"):
            group = key[:5]
            if group not in kr_groups:
                kr_groups[group] = {
                    "key_group": group,
                    "type": "KR_group",
                    "items": []
                }

            kr_groups[group]["items"].append({
                "key": key,
                "texte": item["texte"],
                "critere_mathematique": item["critere_mathematique"]
            })

    final_output = ki_entries + list(kr_groups.values())

    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=2, ensure_ascii=False)

    print(f"✅ Génération terminée : {output_json.name}")

# =================================================

if __name__ == "__main__":
    main()
