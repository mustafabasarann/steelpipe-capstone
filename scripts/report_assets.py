"""Tables and figures for the project report, taken only from stored experiment records.

Writes docs/rapor/tablolar.md and docs/rapor/*.svg (aggregates only). Every table and figure
names its experiment. With Microsoft Edge installed, each figure is also saved as PNG.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from html import escape
from pathlib import Path

from steelpipe.data.contract import PROJECT_ROOT
from steelpipe.evaluation.experiment import EXPERIMENTS_DIR

FOLDER = PROJECT_ROOT / "docs" / "rapor"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
TARGETS = {"uts": "Çekme", "ys": "Akma"}
MODELS = {
    "grade_mean": "Kalite ortalaması",
    "ridge": "Ridge",
    "random_forest": "Random Forest",
    "lightgbm": "LightGBM",
    "xgboost": "XGBoost",
    "mlp": "MLP",
    "ridge_xgboost_average": "Ridge + XGBoost ort.",
}
TESTS = {
    "new_orders": "Yeni sipariş",
    "unseen_melts": "Görülmemiş döküm",
    "forward_in_time": "Zamanda ileri",
}
SERVED = {"uts": "xgboost", "ys": "ridge_xgboost_average"}
BLUE, GRAY, INK, MUTED, GRID = "#257de0", "#a3a3a3", "#191919", "#666666", "#e4e4e4"
ROW, LABEL, PLOT, GAP, TOP = 30, 160, 250, 50, 58


def load(name: str) -> dict:
    return json.loads((EXPERIMENTS_DIR / name / "result.json").read_text(encoding="utf-8"))


def number(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def text(x, y, content, size=13, colour=INK, anchor="start", weight="normal") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{colour}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{escape(content)}</text>'
    )


def panel(left: float, title: str, rows: list[dict], top: float, upper: float, bars: bool) -> str:
    """One set of horizontal bars, or dots with intervals, on a scale from 0 to `upper`."""
    parts = [text(left, top - 26, title, 14, weight="bold")]
    start, bottom = left + LABEL, top + ROW * len(rows)
    for tick in range(0, int(upper) + 1, 10):
        x = start + PLOT * tick / upper
        parts.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bottom}" stroke="{GRID}"/>')
        parts.append(text(x, bottom + 17, str(tick), 11, MUTED, "middle"))
    for position, row in enumerate(rows):
        y = top + ROW * (position + 0.5)
        colour, end = BLUE if row["strong"] else GRAY, start + PLOT * row["value"] / upper
        weight = "bold" if row["strong"] else "normal"
        parts.append(text(start - 10, y + 4, row["label"], 12.5, anchor="end", weight=weight))
        if bars:
            parts.append(
                f'<path d="M{start},{y - 8} H{end - 4} a4,4 0 0 1 4,4 v8 a4,4 0 0 1 -4,4 H{start}z"'
                f' fill="{colour}"/>'
            )
            after = end
        else:
            low, high = (start + PLOT * v / upper for v in row["interval"])
            parts.append(
                f'<line x1="{low}" y1="{y}" x2="{high}" y2="{y}" stroke="{colour}" '
                'stroke-width="2"/>'
                f'<circle cx="{end}" cy="{y}" r="5" fill="{colour}" stroke="#fff" '
                'stroke-width="2"/>'
            )
            after = high
        parts.append(text(after + 7, y + 4, number(row["value"]), 12, INK, weight=weight))
    return "".join(parts)


def figure(name: str, title: str, source: str, panels: list[list[tuple]], bars: bool) -> None:
    """Rows of panels; each panel is (title, rows). All share one scale."""
    tallest = max(
        max([row["value"], *row.get("interval", ())])
        for line in panels
        for _, rows in line
        for row in rows
    )
    upper = 10 * (int(tallest // 10) + 1)
    width = 24 + max(len(line) for line in panels) * (LABEL + PLOT + GAP)
    parts, top = [], 34
    for line in panels:
        top += TOP
        for column, (heading, rows) in enumerate(line):
            left = 16 + column * (LABEL + PLOT + GAP)
            parts.append(panel(left, heading, rows, top, upper, bars))
        top += ROW * max(len(rows) for _, rows in line) + 18
    height = top + 34
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial, sans-serif">'
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>'
        f"{text(16, 28, title, 17, weight='bold')}{''.join(parts)}"
        f"{text(16, height - 12, source, 11, MUTED)}</svg>"
    )
    path = FOLDER / f"{name}.svg"
    path.write_text(svg, encoding="utf-8")
    if EDGE.is_file():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run(
                [EDGE, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                 f"--user-data-dir={profile}", "--force-device-scale-factor=2",
                 f"--window-size={width},{height}", f"--screenshot={path.with_suffix('.png')}",
                 path.as_uri()],
                check=True, capture_output=True, timeout=60,
            )  # fmt: skip


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def percent(value: float, digits: int = 0) -> str:
    return f"%{number(100 * value, digits)}"


def tables() -> str:
    final, chosen = load("0012-final-grouped")["summary"], load("0011-final-selection")["results"]
    random, checks = load("0003-historical-random")["summary"], load("0013-final-checks")["results"]
    tuned, bundle = load("0005-nested-tuning")["summary"], PROJECT_ROOT / "artifacts/models/current"
    coverage = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))["coverage"]
    warnings = load("0008-warning-quality-b")
    parts = [
        "# Rapor için doğrulanmış tablo ve şekiller",
        "`python scripts/report_assets.py` ile deney kayıtlarından üretilir; elle değiştirmeyin. "
        "Köşeli parantez: %95 grup bootstrap aralığı. Birim: MPa.",
        "**Raporda mutlaka yazılmalı:** Modeller aynı 833 kayıtla seçildi ve ölçüldü; bağımsız bir "
        "son test kümesi yoktur. Akma, R² ≥ 0,85 ve RMSE ≤ 30 hedeflerini tutmuyor.",
    ]
    rows = []
    for target, title in TARGETS.items():
        score = final[target]["models"][SERVED[target]]
        met = score["r2"] >= 0.85 and score["rmse"] <= 30
        rows.append(
            [title, MODELS[SERVED[target]], bounds(score, "mae"), bounds(score, "rmse"),
             bounds(score, "r2", 2), "Tutuyor" if met else "**Tutmuyor**"]
        )  # fmt: skip
    header = ["Hedef", "Final model", "MAE", "RMSE", "R²", "R² ≥ 0,85 ve RMSE ≤ 30"]
    parts += ["## Tablo 1. Final modeller, yeni siparişler (deney 0012)", table(header, rows)]

    rows = []
    for model, label in MODELS.items():
        row = [label]
        for target in TARGETS:
            score = final[target]["models"][model]
            row += [bounds(score, "mae"), number(score["rmse"]), number(score["r2"], 2)]
        rows.append(row)
    header = ["Model", "Çekme MAE", "RMSE", "R²", "Akma MAE", "RMSE", "R²"]
    parts += [
        "## Tablo 2. Ayarlanmamış modeller, aynı 50 gruplu bölünme (deney 0012)",
        table(header, rows),
    ]

    rows = [
        [
            MODELS[model],
            *(
                number(tuned[target]["models"][model][metric], digits)
                for target in TARGETS
                for metric, digits in (("mae", 1), ("rmse", 1), ("r2", 2))
            ),
        ]
        for model in MODELS
        if model in tuned["uts"]["models"]
    ]
    parts += [
        "## Tablo 3. İç içe ayarlanmış modeller (deney 0005)",
        "Ridge ve ağaç modellerinde belirgin kazanç yok; yalnız MLP iyileşti.",
        table(["Model", "Çekme MAE", "RMSE", "R²", "Akma MAE", "RMSE", "R²"], rows),
    ]

    for position, (target, title) in enumerate(TARGETS.items(), start=4):
        result = chosen[target]
        rows = [
            [
                f"**{MODELS[model]}**" if model == result["chosen"] else MODELS[model],
                *(number(result["tests"][test][model]["mae"]) for test in TESTS),
                number(worst, 3),
                percent(result["bootstrap_share"].get(model, 0), 1),
            ]
            for model, worst in result["worst_relative_error"].items()
        ]
        parts += [
            f"## Tablo {position}. {title} için final seçim (deney 0011)",
            table(["Model", *TESTS.values(), "En kötü göreli hata", "Bootstrap payı"], rows),
        ]

    rows = [
        [
            title,
            percent(coverage[target]["overall"]["coverage"]),
            percent(checks[target]["forward_in_time"]["coverage"]),
            percent(checks[target]["unseen_melts"]["coverage"]),
        ]
        for target, title in TARGETS.items()
    ]
    parts += [
        "## Tablo 6. %90 aralığın ölçülen kapsaması (deney 0012, 0013)",
        table(["Hedef", "Yeni sipariş", "Zamanda ileri", "Görülmemiş döküm"], rows),
    ]

    rows = []
    for target, title in TARGETS.items():
        old, new = random[target]["xgboost"], final[target]["models"]["xgboost"]
        rows.append(
            [title, *(f"{number(old[m]['mean'], d)} → {number(new[m], d)}"
                      for m, d in (("mae", 1), ("rmse", 1), ("r2", 2)))]
        )  # fmt: skip
    parts += [
        "## Tablo 7. XGBoost: rastgele bölünme → siparişe göre bölünme (deney 0003, 0012)",
        "Rastgele bölünmede test kayıtlarının çoğunun siparişi eğitimde de vardır; iyimserdir.",
        table(["Hedef", "MAE", "RMSE", "R²"], rows),
    ]

    names = {
        "kg/mm2 strength": "Dayanım kg/mm² yazılmış",
        "swapped strength": "Çekme ve Akma yer değiştirmiş",
        "carbon x10": "C on katı",
        "temperature -100": "Fırın sıcaklığı 100 °C düşük",
        "wrong grade": "Yanlış kalite adı",
    }
    rows = [
        [label, percent(warnings["detected"][key]["main_grades"], 1)]
        for key, label in names.items()
    ]
    rows.append(
        ["Doğru kayıt (yanlış alarm)", percent(warnings["clean_records_warned"]["main_grades"], 1)]
    )
    parts += [
        "## Tablo 8. Uyarı alan kayıt oranı, ana kaliteler (deney 0008)",
        table(["Yapay bozma", "Uyarı alan"], rows),
        "## Şekiller",
        "- `sekil-1-modeller`: model karşılaştırması, %95 aralıklarla (deney 0012)",
        "- `sekil-2-secim`: üç genelleme testinde adaylar (deney 0011)",
        "- `sekil-3-kaliteler`: kalite bazında hata (deney 0012)",
    ]
    return "\n\n".join(parts) + "\n"


def bounds(score: dict, metric: str, digits: int = 1) -> str:
    low, high = (number(v, digits) for v in score["interval_95"][metric])
    return f"{number(score[metric], digits)} [{low}; {high}]"


def figures() -> None:
    final, chosen = load("0012-final-grouped")["summary"], load("0011-final-selection")["results"]

    def scored(target):
        models = final[target]["models"]
        return [
            {"label": MODELS[m], "value": models[m]["mae"], "strong": m == SERVED[target],
             "interval": models[m]["interval_95"]["mae"]}
            for m in sorted(MODELS, key=lambda m: models[m]["mae"])
        ]  # fmt: skip

    figure(
        "sekil-1-modeller",
        "Yeni siparişlerde ortalama mutlak hata (MPa)",
        "Deney 0012. Çizgi: %95 grup bootstrap aralığı. Mavi: final model.",
        [[(title, scored(target)) for target, title in TARGETS.items()]],
        bars=False,
    )
    figure(
        "sekil-2-secim",
        "Adayların üç genelleme testindeki ortalama mutlak hatası (MPa)",
        "Deney 0011. Mavi: önceden yazılmış kuralın seçtiği model.",
        [
            [
                (
                    f"{title}: {label}",
                    [
                        {"label": MODELS[m], "value": v["mae"],
                         "strong": m == chosen[target]["chosen"]}
                        for m, v in chosen[target]["tests"][test].items()
                    ],
                )
                for test, label in TESTS.items()
            ]
            for target, title in TARGETS.items()
        ],
        bars=True,
    )  # fmt: skip
    figure(
        "sekil-3-kaliteler",
        "Final modellerin kalite bazında ortalama mutlak hatası (MPa)",
        "Deney 0012. En az 65 kayıtlı kaliteler; parantez içi kayıt sayısı.",
        [
            [
                (
                    title,
                    [
                        {"label": f"{g} ({v['records']})", "value": v["mae"], "strong": True}
                        for g, v in final[target]["models"][SERVED[target]]["mae_by_grade"].items()
                    ],
                )
                for target, title in TARGETS.items()
            ]
        ],
        bars=True,
    )


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "tablolar.md").write_text(tables(), encoding="utf-8", newline="\n")
    figures()
    print(*sorted(p.name for p in FOLDER.iterdir()), sep="\n")
