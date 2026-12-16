"""A4 PDF with the recipe, the estimates, their reliability, warnings and alternatives."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from fpdf import FPDF, FontFace

from steelpipe.data.contract import DataError
from steelpipe.narrative.template import TARGET_NAMES
from steelpipe.recipe.search import Target
from steelpipe.service import (
    LABELS,
    MISSING_INPUTS,
    NOT_APPROVED,
    Explanation,
    PipeInputs,
    Prediction,
)

# Turkish letters need a Unicode font; these are part of Windows and common Linux systems.
FONTS = (
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
)
BLUE, GREY, LIGHT, RED = (31, 78, 121), (95, 95, 95), (228, 234, 241), (156, 42, 26)
WIDTH = 180
DISCLAIMER = (
    f"{NOT_APPROVED} Gözlenen aralıklar geçmiş kayıtlardan gelir, onaylı üretim sınırı değildir."
)


class _Page(FPDF):
    def footer(self) -> None:
        self.set_y(-18)
        self.set_font("body", size=7.5)
        self.set_text_color(*GREY)
        self.multi_cell(WIDTH, 3.6, f"{DISCLAIMER} Sayfa {self.page_no()}/{{nb}}")


def _number(value: float, digits: int = 4) -> str:
    return f"{value:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",")


def build_report(
    inputs: PipeInputs,
    prediction: Prediction,
    explanation: dict[str, Explanation],
    comment: str,
    info: dict,
    alternatives: pd.DataFrame | None = None,
    targets: dict[str, Target] | None = None,
    created: date | None = None,
) -> bytes:
    fonts = next((pair for pair in FONTS if all(Path(p).is_file() for p in pair)), None)
    if fonts is None:
        raise DataError("no font with Turkish letters was found for the PDF report")
    page = _Page(format="A4")
    page.add_font("body", "", fonts[0])
    page.add_font("body", "B", fonts[1])
    page.set_title("SteelPipe dayanım tahmin raporu")
    page.set_margins(15, 14, 15)
    page.set_auto_page_break(True, margin=20)
    page.add_page()
    _header(page, inputs, created or date.today(), info)
    if targets:
        wanted = "; ".join(f"{TARGET_NAMES[n]} {targets[n].describe()}" for n in TARGET_NAMES)
        _text(page, f"İstenen hedef: {wanted}")
    _estimates(page, prediction)
    _recipe(page, inputs)
    _warnings(page, prediction)
    _contributions(page, explanation)
    _heading(page, "Yorum")
    _text(page, comment)
    if alternatives is not None and not alternatives.empty:
        _alternatives(page, alternatives, prediction)
    _method(page, inputs.grade, info)
    return bytes(page.output())


def _heading(page: FPDF, title: str) -> None:
    if page.will_page_break(22):
        page.add_page()
    page.ln(2.5)
    page.set_font("body", "B", 10.5)
    page.set_text_color(*BLUE)
    page.cell(WIDTH, 6, title, new_x="LMARGIN", new_y="NEXT")
    page.set_text_color(0)


def _text(page: FPDF, text: str, size: float = 9) -> None:
    page.set_font("body", size=size)
    page.multi_cell(WIDTH, size * 0.5, text, align="L", new_x="LMARGIN", new_y="NEXT")


def _header(page: FPDF, inputs: PipeInputs, created: date, info: dict) -> None:
    page.set_font("body", "B", 15)
    page.set_text_color(*BLUE)
    page.cell(WIDTH, 8, "Çelik boru dayanım tahmin raporu", new_x="LMARGIN", new_y="NEXT")
    page.set_text_color(*GREY)
    labels = {
        "reference": "  |  GEÇİCİ MODEL, üretim kararı için değildir",
        "demo": "  |  DEMO, yapay veri",
    }
    status = labels.get(info["status"], "")
    _text(page, f"{created:%d.%m.%Y}  |  Sac kalite: {inputs.grade}{status}")
    page.set_text_color(0)


def _estimates(page: FPDF, prediction: Prediction) -> None:
    page.ln(2)
    top, box = page.get_y(), (WIDTH - 6) / 2
    for column, name in enumerate(TARGET_NAMES):
        estimate, left = getattr(prediction, name), 15 + column * (box + 6)
        page.set_fill_color(*LIGHT)
        page.rect(left, top, box, 21, style="F")
        page.set_xy(left + 3, top + 1.5)
        page.set_font("body", size=9)
        page.cell(box - 6, 5, f"{TARGET_NAMES[name]} dayanımı")
        page.set_xy(left + 3, top + 6.5)
        page.set_font("body", "B", 16)
        page.cell(box - 6, 8, f"{estimate.value:.0f} MPa")
        page.set_xy(left + 3, top + 14.5)
        page.set_font("body", size=8.5)
        page.cell(box - 6, 5, f"Beklenen aralık {estimate.low:.0f}–{estimate.high:.0f} MPa (%90)")
    page.set_xy(15, top + 22)


def _plain(page: FPDF) -> None:
    """Tables take over the last fill and line colours, so reset them first."""
    page.set_fill_color(255, 255, 255)
    page.set_draw_color(*GREY)


def _recipe(page: FPDF, inputs: PipeInputs) -> None:
    _heading(page, "Girdiler")
    values = inputs.model_dump()
    cells = [
        (LABELS[name], value if isinstance(value, str) else _number(value))
        for name, value in values.items()
        if name != "grade"
    ]
    page.set_font("body", size=8.5)
    _plain(page)
    with page.table(
        width=WIDTH, col_widths=(34, 26) * 3, first_row_as_headings=False, line_height=4.6
    ) as table:
        for start in range(0, len(cells), 3):
            row = table.row()
            chunk = cells[start : start + 3]
            for label, value in chunk + [("", "")] * (3 - len(chunk)):
                row.cell(label)
                row.cell(value)


def _warnings(page: FPDF, prediction: Prediction) -> None:
    _heading(page, "Uyarılar")
    if not prediction.warnings:
        _text(
            page, "Girdilerde belirgin bir sapma bulunmadı. Bu, tahminin doğru olduğunu göstermez."
        )
        return
    page.set_text_color(*RED)
    for warning in prediction.warnings:
        _text(page, f"• {warning}")
    _text(page, "Yukarıdaki beklenen aralıklar bu girdiler için geçerli olmayabilir.")
    page.set_text_color(0)


def _contributions(page: FPDF, explanation: dict[str, Explanation], count: int = 5) -> None:
    _heading(page, "Tahmini etkileyen girdiler (MPa, genel ortalamaya göre)")
    rows = {
        name: sorted(explanation[name].contributions.items(), key=lambda item: -abs(item[1]))
        for name in TARGET_NAMES
    }
    largest = max((abs(v) for part in rows.values() for _, v in part), default=1) or 1
    top, half = page.get_y(), WIDTH / 2
    for column, name in enumerate(TARGET_NAMES):
        left = 15 + column * half
        page.set_xy(left, top)
        page.set_font("body", "B", 8.5)
        page.cell(half, 4.5, TARGET_NAMES[name])
        page.set_font("body", size=8)
        axis = left + 59  # bars grow left and right from here
        for line, (label, value) in enumerate(rows[name][:count]):
            y = top + 5 + line * 4.6
            page.set_xy(left, y)
            page.cell(33, 4, LABELS[label])
            length = 17 * abs(value) / largest
            page.set_fill_color(*(BLUE if value >= 0 else RED))
            page.rect(axis if value >= 0 else axis - length, y + 0.7, max(length, 0.2), 2.8, "F")
            page.set_xy(left + 76, y)
            page.cell(12, 4, f"{value:+.0f}".replace("-", "−"), align="R")
        page.set_draw_color(*GREY)
        page.line(axis, top + 5, axis, top + 5 + count * 4.6)
    page.set_xy(15, top + 6 + count * 4.6)


def _alternatives(page: FPDF, alternatives: pd.DataFrame, prediction: Prediction) -> None:
    _heading(page, "Geçmişte kaydedilmiş alternatif proses ayarları")
    headers = ("Fırın", "Makine", "Sıcaklık", "Hız", "Sç.Def", "Çekme", "Akma", "Sipariş", "Durum")
    page.set_font("body", size=8)
    _plain(page)
    heading = FontFace(emphasis="BOLD", color=(0, 0, 0), fill_color=LIGHT)
    with page.table(
        width=WIDTH,
        col_widths=(20, 24, 16, 12, 14, 14, 14, 14, 34),
        line_height=4.4,
        text_align="CENTER",
        headings_style=heading,
    ) as table:
        table.row(headers)
        for item in alternatives.itertuples():
            table.row(
                (
                    item.furnace,
                    item.draw_machine,
                    _number(item.furnace_temp, 1),
                    _number(item.furnace_speed, 1),
                    _number(item.deformation, 3),
                    f"{item.uts:.0f}",
                    f"{item.ys:.0f}",
                    str(item.orders),
                    item.status,
                )
            )
    _text(
        page,
        f"Çekme (±{prediction.uts.margin:.0f}) ve Akma (±{prediction.ys.margin:.0f}) bu kimya "
        "için model tahminidir, MPa. Sipariş: ayarın kaç siparişte kullanıldığı.",
        7.5,
    )


def _method(page: FPDF, grade: str, info: dict) -> None:
    _heading(page, "Tahminin güvenilirliği")
    parts = [
        f"{TARGET_NAMES[name]}: ortalama mutlak hata "
        f"{_number(info['metrics'][name]['mae'], 1)} MPa, "
        f"R² {_number(info['metrics'][name]['r2'], 2)}"
        for name in TARGET_NAMES
    ]
    own = [
        info["comparison"][name]["models"][info["evaluated_as"][name]]["mae_by_grade"].get(grade)
        for name in TARGET_NAMES
    ]
    if all(own):
        errors = " ve ".join(
            f"{TARGET_NAMES[name]} için {_number(part['mae'], 1)} MPa"
            for name, part in zip(TARGET_NAMES, own, strict=True)
        )
        _text(page, f"{grade} kalitesinde ortalama mutlak hata {errors}.", 8)
    else:
        _text(page, f"{grade} kalitesinin kaydı, ayrı bir hata ölçümü için yetersiz.", 8)
    _text(page, MISSING_INPUTS, 8)
    _text(
        page,
        f"Tüm kalitelerde, yeni siparişleri taklit eden testte {'; '.join(parts)}. "
        f"Beklenen aralık, bu testteki tahminlerin %90'ını kapsar. "
        "Model aynı kayıtlarla seçildi; bağımsız bir test kümesi yoktur. "
        f"Model {info['records']} kayıtla eğitildi "
        f"(veri {info['data_sha256'][:8]}, deney {info['experiment']}).",
        8,
    )
