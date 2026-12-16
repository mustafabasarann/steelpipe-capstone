"""Experiment 0014: how well do rules and the local models recognise unfamiliar headers?

All headers and values are invented; no company data is used. The first tables showed which
mistakes rules can prevent. HELD_OUT was written after those rules and before its first run.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from steelpipe.data.contract import PROJECT_ROOT
from steelpipe.data.intake import profile, recognise
from steelpipe.narrative.column_mapper import propose

NAME = "0014-column-mapping-b"
# header, true field or None, lowest and highest value (None: text)
DEVELOPMENT = {
    "german": [
        ("Werkstoff", "grade", None), ("Kohlenstoff", "c", (0.05, 0.25)),
        ("Mangan Mn", "mn", (0.4, 1.5)), ("Silizium", "si", (0.01, 0.4)),
        ("Schwefel", None, (0.001, 0.03)), ("Phosphor", None, (0.005, 0.03)),
        ("Zugfestigkeit Rm N/mm2", "uts", (450, 800)), ("Streckgrenze ReH", "ys", (350, 750)),
        ("Bruchdehnung A5", None, (5, 35)), ("Härte HV10", None, (130, 240)),
        ("Glühtemperatur", "furnace_temp", (880, 950)), ("Charge", None, None),
    ],
    "turkish": [
        ("Malzeme cinsi", "grade", None), ("Karbon oranı %", "c", (0.05, 0.25)),
        ("Mangan yüzdesi", "mn", (0.4, 1.5)), ("Kükürt", None, (0.001, 0.03)),
        ("Kopma mukavemeti", "uts", (450, 800)), ("Akma sınırı", "ys", (350, 750)),
        ("Kopma uzaması", None, (5, 35)), ("Tavlama ısısı", "furnace_temp", (880, 950)),
        ("Fırın bant ilerleme hızı", "furnace_speed", (10, 60)), ("Dış çap mm", None, (20, 90)),
        ("Et kalınlığı mm", None, (2, 9)), ("Çekme tezgahı", "draw_machine", None),
    ],
    "english": [
        ("alloy_designation", "grade", None), ("wt_C", "c", (0.05, 0.25)),
        ("wt_Mn", "mn", (0.4, 1.5)), ("wt_Si", "si", (0.01, 0.4)), ("wt_P", None, (0.005, 0.03)),
        ("wt_Nb", None, (0, 0.05)), ("wt_Cr", "cr", (0, 0.3)),
        ("max_stress_MPa", "uts", (450, 800)),
        ("sigma_y", "ys", (350, 750)), ("elong_pct", None, (5, 35)),
        ("temper_T", None, (400, 650)), ("area_red_draw", "deformation", (5, 40)),
        ("fatigue_limit", None, (200, 380)), ("charpy_J", None, (20, 150)),
    ],
    "short": [
        ("Mat.", "grade", None), ("C%", "c", (0.05, 0.25)), ("Mn%", "mn", (0.4, 1.5)),
        ("Al%", None, (0.01, 0.05)), ("N ppm", None, (30, 90)), ("UTS_avg", "uts", (450, 800)),
        ("YS0.2", "ys", (350, 750)), ("El.", None, (5, 35)), ("HRB", None, (70, 99)),
        ("Norm. T", "furnace_temp", (880, 950)), ("OD", None, (20, 90)), ("WT", None, (2, 9)),
    ],
}  # fmt: skip


HELD_OUT = {
    "french": [
        ("Nuance", "grade", None), ("Carbone", "c", (0.05, 0.25)),
        ("Manganèse", "mn", (0.4, 1.5)), ("Soufre", None, (0.001, 0.03)),
        ("Résistance à la traction", "uts", (450, 800)),
        ("Limite d'élasticité", "ys", (350, 750)), ("Allongement", None, (5, 35)),
        ("Température de recuit", "furnace_temp", (880, 950)), ("Coulée", None, None),
    ],
    "factory": [
        ("Kalite kodu", "grade", None), ("Kimya C", "c", (0.05, 0.25)),
        ("Kimya Mn", "mn", (0.4, 1.5)), ("Kimya S", None, (0.001, 0.03)),
        ("Rm ölçülen", "uts", (450, 800)), ("Rp0,2 ölçülen", "ys", (350, 750)),
        ("Normalizasyon sıcaklığı", "furnace_temp", (880, 950)),
        ("Kesit daralması %", "deformation", (5, 40)), ("Operatör", None, None),
        ("Vardiya", None, (1, 3)), ("Boy mm", None, (3000, 12000)), ("Fırın adı", "furnace", None),
    ],
    "paper": [
        ("Sample", None, None), ("Steel", "grade", None), ("[C]", "c", (0.05, 0.25)),
        ("[Mn]", "mn", (0.4, 1.5)), ("[Cu]", "cu", (0, 0.2)), ("[B] ppm", None, (0, 30)),
        ("grain size um", None, (5, 30)), ("pearlite fraction", None, (5, 40)),
        ("Drawing strain", "deformation", (0.1, 0.6)), ("T_anneal", "furnace_temp", (880, 950)),
        ("sigma_UTS", "uts", (450, 800)), ("sigma_0.2", "ys", (350, 750)),
        ("strain at fracture", None, (0.05, 0.35)),
    ],
    "erp": [
        ("MATNR", None, None), ("QUALITY_CD", "grade", None), ("CHEM_C", "c", (0.05, 0.25)),
        ("CHEM_SI", "si", (0.01, 0.4)), ("CHEM_V", "v", (0, 0.08)), ("CHEM_TI", None, (0, 0.03)),
        ("TENS_STR", "uts", (450, 800)), ("YLD_STR", "ys", (350, 750)),
        ("YS_UTS_RATIO", None, (0.7, 0.98)), ("LINE_SPD", "furnace_speed", (10, 60)),
        ("WEIGHT_KG", None, (500, 4000)), ("DRAW_BENCH", "draw_machine", None),
    ],
}  # fmt: skip


def table(rows: list[tuple]) -> pd.DataFrame:
    rng, columns = np.random.default_rng(0), {}
    for header, _, span in rows:
        columns[header] = [f"T{i}" for i in range(30)] if span is None else rng.uniform(*span, 30)
    return pd.DataFrame(columns)


def measure(tables: dict[str, list[tuple]], models: tuple[str, ...] | None) -> dict:
    right = wrong = total = 0
    mistakes, missed, seconds = [], [], 0.0
    for name, rows in tables.items():
        truth = {header: field for header, field, _ in rows if field}
        facts = profile(table(rows))
        found = {column: match.field for column, match in recognise(facts).items()}
        if models:
            clock = time.perf_counter()
            proposal = propose(facts.drop(index=list(found)), set(found.values()), models=models)
            seconds += time.perf_counter() - clock
            if proposal is None:
                raise SystemExit("the local model did not answer")
            found |= proposal
        total += len(truth)
        right += sum(truth.get(column) == field for column, field in found.items())
        bad = {c: f for c, f in found.items() if truth.get(c) != f}
        wrong += len(bad)
        mistakes += [f"{name}: {c} -> {f} (true: {truth.get(c)})" for c, f in bad.items()]
        missed += [f"{name}: {c}" for c in truth if c not in found]
    return {
        "columns_to_find": total, "right": right, "wrong": wrong,
        "seconds_per_table": round(seconds / len(tables), 1),
        "mistakes": mistakes, "missed": missed,
    }  # fmt: skip


def main() -> None:
    methods = {"rules": None, "qwen2.5:7b": ("qwen2.5:7b",), "qwen2.5:3b": ("qwen2.5:3b",)}
    result = {
        part: {method: measure(tables, models) for method, models in methods.items()}
        for part, tables in (("development", DEVELOPMENT), ("held_out", HELD_OUT))
    }
    folder = PROJECT_ROOT / "artifacts" / "experiments" / NAME
    if folder.exists():
        raise SystemExit(f"experiment {NAME} already exists")
    folder.mkdir(parents=True)
    text = json.dumps(result, indent=1, ensure_ascii=False)
    (folder / "result.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
