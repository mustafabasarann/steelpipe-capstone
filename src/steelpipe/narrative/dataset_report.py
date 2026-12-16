"""Deterministic Turkish summary of a dataset comparison. It is also the model's only source."""

from __future__ import annotations

from steelpipe.data.intake import LEVELS, PROCESS, Compatibility, Match
from steelpipe.features.build import NUMERIC
from steelpipe.service import FILE_LABELS

CAVEAT = (
    "Bu bir ön elemedir: ürün biçimi, son ısıl işlem ve deney yöntemi tablodan anlaşılmaz, "
    "ayrıca doğrulanmalı."
)


def issues(result: Compatibility, matches: dict[str, Match]) -> list[str]:
    """Every problem the numbers show, most serious first."""
    found = []
    units = [column for column, match in matches.items() if match.unit == ""]
    if units:
        found.append(f"Birimi bilinmeyen sütunlar hesaba katılmadı: {', '.join(units)}.")
    for name, title in (("uts", "Çekme"), ("ys", "Akma")):
        if not result.ranges.loc[name, "records"]:
            found.append(f"{title} dayanımı yok.")
    process = [FILE_LABELS[name] for name in PROCESS if name in result.missing]
    if process:
        found.append(f"Proses bilgisi eksik: {', '.join(process)}.")
    others = [FILE_LABELS[n] for n in result.missing if n not in PROCESS]
    if others:
        found.append(f"Modelin kullandığı diğer eksik alanlar: {', '.join(others)}.")
    if result.usable and result.near_share < 0.5:
        found.append(
            f"Kullanılabilir kayıtların yalnız %{100 * result.near_share:.0f} kadarının kimyası "
            "firma kayıtlarına yakın."
        )
    for name in (*NUMERIC, "uts", "ys"):
        inside = result.ranges.loc[name, "inside"]
        if inside < 0.5:
            found.append(
                f"{FILE_LABELS[name]} değerlerinin %{100 * (1 - inside):.0f} kadarı firma "
                "aralığının dışında."
            )
    if result.impossible:
        found.append(
            f"{result.impossible} kayıtta dayanım pozitif değil veya Akma, Çekme'den küçük değil."
        )
    if result.repeated:
        found.append(f"{result.repeated} kayıt, kimyası ve dayanımıyla daha önce geçiyor.")
    if result.shared_chemistries:
        found.append(
            f"{result.shared_chemistries} kimya firma kayıtlarında da aynen var; aynı döküm "
            "olabilir, eğitim ve test ayrımında birlikte tutulmalı."
        )
    return found


def describe_dataset(result: Compatibility, matches: dict[str, Match]) -> str:
    sentences = [
        f"Dosyada {result.records} kayıt var; {result.usable} kayıtta karbon, mangan ve en az bir "
        f"geçerli dayanım değeri bulunuyor. Farklı kimya sayısı {result.recipes}.",
        f"Ön eleme sonucu: {LEVELS[result.level]}.",
        *issues(result, matches)[:4],
        CAVEAT,
    ]
    return " ".join(sentences)
