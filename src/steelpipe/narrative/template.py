"""Deterministic Turkish comment. It always works and is the source for the language model."""

from __future__ import annotations

from steelpipe.service import LABELS, Estimate, Explanation, PipeInputs, Prediction

TARGET_NAMES = {"uts": "Çekme", "ys": "Akma"}
SMALL_EFFECT = 1.0  # MPa; smaller contributions are not worth a sentence


def describe(
    inputs: PipeInputs, prediction: Prediction, explanation: dict[str, Explanation]
) -> str:
    sentences = [_strength(name, inputs.grade, getattr(prediction, name)) for name in TARGET_NAMES]
    sentences += [_drivers(name, explanation[name]) for name in TARGET_NAMES]
    count = len(prediction.warnings)
    if count:
        sentences.append(
            f"Bu girdiler için {count} uyarı var; tahmin, uyarılar incelenmeden kullanılmamalı."
        )
    else:
        sentences.append(
            "Girdilerde belirgin bir sapma bulunmadı; bu, tahminin doğru olduğunu göstermez."
        )
    sentences.append(
        "Etkiler modelin geçmiş kayıtlardan öğrendiği ilişkilerdir, neden-sonuç kanıtı değildir."
    )
    return " ".join(sentences)


def _strength(name: str, grade: str, estimate: Estimate) -> str:
    return (
        f"{grade} kalitesi için {TARGET_NAMES[name]} dayanımı tahmini {estimate.value:.0f} MPa, "
        f"beklenen aralık {estimate.low:.0f}–{estimate.high:.0f} MPa."
    )


def _drivers(name: str, explanation: Explanation) -> str:
    ordered = sorted(explanation.contributions.items(), key=lambda item: -abs(item[1]))
    parts = [
        f"{LABELS[column]} ({'+' if value > 0 else '−'}{abs(value):.0f} MPa)"
        for column, value in ordered[:3]
        if abs(value) >= SMALL_EFFECT
    ]
    if not parts:
        return f"{TARGET_NAMES[name]} tahmini genel ortalamaya yakın, belirgin bir etki yok."
    return (
        f"{TARGET_NAMES[name]} tahminini genel ortalamadan ({explanation.base:.0f} MPa) "
        f"en çok uzaklaştıran girdiler: {', '.join(parts)}."
    )
