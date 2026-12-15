"""Streamlit interface. Run: streamlit run app/streamlit_app.py"""

import streamlit as st

from steelpipe.data.contract import DataError
from steelpipe.service import LABELS, Estimate, PipeInputs, load_service

ELEMENTS = ("c", "mn", "si", "cr", "mo", "v", "ni", "cu")

st.set_page_config(page_title="SteelPipe", layout="wide")


@st.cache_resource
def service():
    return load_service()


def mpa(value: float) -> str:
    return f"{value:.0f} MPa"


def show_estimate(title: str, estimate: Estimate) -> None:
    st.metric(title, mpa(estimate.value))
    scope = "bu kalitedeki" if estimate.margin_is_grade_specific else "az kayıtlı kalitelerdeki"
    st.caption(
        f"Beklenen aralık {estimate.low:.0f}–{estimate.high:.0f} MPa. Yeni sipariş testinde "
        f"{scope} tahminlerin %90'ı ±{estimate.margin:.0f} MPa içinde kaldı."
    )


st.title("Çelik boru dayanım tahmini")

try:
    predictor = service()
except DataError as error:
    st.error(f"Model yüklenemedi: {error}")
    st.stop()

if predictor.info["status"] != "final":
    st.info("Bu sürüm geçici referans modeli kullanır. Üretim kararı için kullanmayın.")

left, right = st.columns([3, 2], gap="large")

with left:
    grade = st.selectbox(LABELS["grade"], predictor.grades)
    typical = predictor.typical(grade)
    st.caption("Alanlar bu kalitenin tipik değerleriyle doludur. Kendi değerlerinizi girin.")

    values: dict = {"grade": grade}
    with st.form(f"recipe-{grade}", border=False):
        st.subheader("Proses")
        columns = st.columns(2)
        for column, name in zip(columns, ("furnace", "draw_machine"), strict=True):
            options = predictor.options(name)
            values[name] = column.selectbox(
                LABELS[name], options, options.index(getattr(typical, name)), key=f"{grade}-{name}"
            )
        columns = st.columns(3)
        for column, (name, step, form, unit) in zip(
            columns,
            (
                ("furnace_temp", 1.0, "%.0f", " (°C)"),
                ("furnace_speed", 1.0, "%.1f", ""),
                ("deformation", 0.01, "%.3f", ""),
            ),
            strict=True,
        ):
            values[name] = column.number_input(
                LABELS[name] + unit, 0.0, None, getattr(typical, name), step, form,
                key=f"{grade}-{name}",
            )  # fmt: skip
        st.subheader("Kimyasal bileşim (%)")
        columns = st.columns(4)
        for position, name in enumerate(ELEMENTS):
            values[name] = columns[position % 4].number_input(
                LABELS[name], 0.0, 100.0, getattr(typical, name), 0.001, "%.4f",
                key=f"{grade}-{name}",
            )  # fmt: skip
        submitted = st.form_submit_button("Tahmin et", type="primary")

with right:
    st.subheader("Sonuç")
    if not submitted:
        st.write("Değerleri girip **Tahmin et** düğmesine basın.")
    elif any(
        not values[name] for name in ("c", "mn", "furnace_temp", "furnace_speed", "deformation")
    ):
        st.error("C, Mn, fırın sıcaklığı, fırın hızı ve Sç.Def sıfırdan büyük olmalı.")
    else:
        result = predictor.predict(PipeInputs(**values))
        columns = st.columns(2)
        with columns[0]:
            show_estimate("Çekme dayanımı", result.uts)
        with columns[1]:
            show_estimate("Akma dayanımı", result.ys)
        for warning in result.warnings:
            st.warning(warning)
        if result.warnings:
            st.write("**Yukarıdaki hata payı bu girdiler için geçerli olmayabilir.**")
        else:
            st.success(
                "Her girdi tek tek bu kalitede gözlenen aralıkta. "
                "Değerlerin birlikte denenip denenmediği kontrol edilmedi."
            )
        st.caption("Gözlenen aralıklar geçmiş kayıtlardan gelir, onaylı üretim sınırı değildir.")
