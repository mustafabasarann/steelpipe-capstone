"""Streamlit interface. Run: streamlit run app/streamlit_app.py"""

import plotly.graph_objects as go
import streamlit as st

from steelpipe.data.contract import DataError
from steelpipe.narrative.ollama_client import reword
from steelpipe.narrative.template import TARGET_NAMES, describe
from steelpipe.recipe.search import REACHED, SAFE, SETTING, UNSEEN, Target
from steelpipe.report.a4 import build_report
from steelpipe.service import (
    LABELS,
    MISSING_INPUTS,
    NOT_APPROVED,
    Estimate,
    PipeInputs,
    empty_workbook,
    load_service,
)

ELEMENTS = ("c", "mn", "si", "cr", "mo", "v", "ni", "cu")
MODEL_NAMES = {
    "mean": "Genel ortalama", "grade_mean": "Kalite ortalaması", "ridge": "Ridge",
    "random_forest": "Random Forest", "lightgbm": "LightGBM", "xgboost": "XGBoost", "mlp": "MLP",
    "ridge_xgboost_average": "Ridge + XGBoost ortalaması",
    "selected": "Seçilen yordam",
}  # fmt: skip
UP, DOWN, GREY = "#257de0", "#ec4647", "#8a8a8a"
NOT_A_LIMIT = "Gözlenen aralıklar geçmiş kayıtlardan gelir, onaylı üretim sınırı değildir."

st.set_page_config(page_title="SteelPipe", layout="wide")


@st.cache_resource
def service():
    return load_service()


def number(value: float, digits: int = 1) -> str:
    text = f"{value:.{digits}f}"
    return (text.lstrip("-") if float(text) == 0 else text).replace(".", ",")


def show_estimate(title: str, estimate: Estimate) -> None:
    st.metric(title, f"{estimate.value:.0f} MPa")
    scope = "bu kalitedeki" if estimate.margin_is_grade_specific else "az kayıtlı kalitelerdeki"
    st.caption(
        f"Beklenen aralık {estimate.low:.0f}–{estimate.high:.0f} MPa. Yeni sipariş testinde "
        f"{scope} tahminlerin %90'ı ±{estimate.margin:.0f} MPa içinde kaldı."
    )


def bars(values: dict[str, float], signed: bool) -> go.Figure:
    """Horizontal bars, largest on top; signed values grow from zero in two colours."""
    ordered = sorted(values.items(), key=lambda item: abs(item[1]))
    numbers = [value for _, value in ordered]
    largest = max([abs(value) for value in numbers] + [1])
    figure = go.Figure(
        go.Bar(
            x=numbers,
            y=[LABELS[name] for name, _ in ordered],
            orientation="h",
            marker={"color": [UP if value >= 0 else DOWN for value in numbers], "cornerradius": 4},
            text=[f"{value:+.0f}" if signed else f"{value:.1f}" for value in numbers],
            textposition="outside",
            hovertemplate="%{y}: %{x:.1f} MPa<extra></extra>",
        )
    )
    left = -1.4 * largest if signed else 0
    figure.update_layout(
        height=40 + 26 * len(ordered),
        margin={"l": 0, "r": 0, "t": 0, "b": 30},
        bargap=0.35,
        xaxis={"title": "MPa", "range": [left, 1.4 * largest], "zerolinecolor": GREY},
        separators=",.",
    )
    return figure


def chemistry_fields(prefix: str, typical: PipeInputs) -> dict:
    values, columns = {}, st.columns(4)
    for position, name in enumerate(ELEMENTS):
        values[name] = columns[position % 4].number_input(
            LABELS[name], 0.0, 100.0, getattr(typical, name), 0.001, "%g", key=f"{prefix}-{name}"
        )
    return values


def positive(values: dict, names: tuple[str, ...]) -> bool:
    if all(values[name] for name in names):
        return True
    st.error(f"{', '.join(LABELS[name] for name in names)} sıfırdan büyük olmalı.")
    return False


def predict_screen(predictor) -> None:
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
                    LABELS[name],
                    options,
                    options.index(getattr(typical, name)),
                    key=f"{grade}-{name}",
                )
            fields = (
                ("furnace_temp", 1.0, "%.0f", " (°C)"),
                ("furnace_speed", 1.0, "%.1f", ""),
                ("deformation", 0.01, "%.3f", ""),
            )
            for column, (name, step, form, unit) in zip(st.columns(3), fields, strict=True):
                values[name] = column.number_input(
                    LABELS[name] + unit, 0.0, None, getattr(typical, name), step, form,
                    key=f"{grade}-{name}",
                )  # fmt: skip
            st.subheader("Kimyasal bileşim (%)")
            values |= chemistry_fields(grade, typical)
            submitted = st.form_submit_button("Tahmin et", type="primary")
    with right:
        st.subheader("Sonuç")
        if submitted:
            st.session_state.pop("comment", None)
            st.session_state.pop("recipe", None)
            needed = ("c", "mn", "furnace_temp", "furnace_speed", "deformation")
            if positive(values, needed):
                st.session_state["recipe"] = PipeInputs(**values)
        recipe = st.session_state.get("recipe")
        if recipe is None or recipe.grade != grade:
            if not submitted:
                st.write("Değerleri girip **Tahmin et** düğmesine basın.")
            return
        result = predictor.predict(recipe)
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
            st.info(
                "Girdilerde belirgin bir sapma bulunmadı. Bu, tahminin doğru olduğunu göstermez."
            )
        if result.ys.high > result.uts.value:
            st.caption("Aralıklar ayrı ayrı hesaplanır; gerçekte Akma, Çekme'yi aşamaz.")
        st.caption(f"{MISSING_INPUTS} {NOT_A_LIMIT}")
    show_details(predictor, recipe, result)


def show_details(predictor, recipe: PipeInputs, result) -> None:
    explanation = predictor.explain(recipe)
    text = describe(recipe, result, explanation)
    st.divider()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Tahmini ne etkiledi?")
        st.caption(
            "Genel ortalamaya göre fark, MPa. Modelin öğrendiği ilişkiyi gösterir, "
            "neden-sonuç kanıtı değildir. Sac kalite çubuğu, kimyanın açıklamadığı farktır."
        )
        for column, (name, title) in zip(st.columns(2), TARGET_NAMES.items(), strict=True):
            largest = sorted(explanation[name].contributions.items(), key=lambda i: -abs(i[1]))[:7]
            column.markdown(f"**{title}**")
            column.plotly_chart(
                bars(dict(largest), signed=True),
                config={"displayModeBar": False},
                key=f"why-{name}",
            )
    with right:
        st.subheader("Yorum")
        st.write(text)
        if st.button("Yerel dil modeliyle yeniden yaz"):
            required = {
                TARGET_NAMES[name]: f"{getattr(result, name).value:.0f}" for name in TARGET_NAMES
            }
            with st.spinner("Yerel model yazıyor…"):
                st.session_state["comment"] = reword(text, required) or ""
        comment = st.session_state.get("comment")
        if comment:
            st.info(comment)
            st.caption(
                "Dil modeli yazdı, sayılar hesapla karşılaştırıldı. Esas olan üstteki metindir."
            )
        elif comment == "":
            st.caption("Dil modeli kapalı veya yanıtı denetimi geçmedi. Üstteki metin geçerlidir.")
        download_report(predictor, recipe, result, explanation, text, None, "predict-pdf")
        if st.button("Karşılaştırma için sakla"):
            st.session_state["saved"] = recipe
        saved = st.session_state.get("saved")
        if saved is not None and saved != recipe:
            show_comparison(predictor, saved, recipe)


def show_comparison(predictor, saved: PipeInputs, recipe: PipeInputs) -> None:
    found = predictor.compare(saved, recipe)
    st.subheader("Saklanan girdilere göre fark")
    for name, title in TARGET_NAMES.items():
        note = "" if found.clear[name] else " Hata payından küçük, güvenilir bir fark sayılmaz."
        difference = f"{found.difference[name]:+.0f}".replace("-", "−")
        st.write(f"**{title}: {difference} MPa.**{note}")
    st.table(
        [
            {"Girdi": LABELS[name], "Saklanan": str(before), "Şimdiki": str(after)}
            for name, (before, after) in found.changed.items()
        ]
    )


def download_report(
    predictor, recipe, result, explanation, text, alternatives, key, targets=None
) -> None:
    try:
        content = build_report(
            recipe, result, explanation, text, predictor.info, alternatives, targets
        )
    except DataError:
        st.caption("PDF için Türkçe karakterli yazı tipi bulunamadı.")
        return
    st.download_button(
        "A4 raporu indir (PDF)", content, "steelpipe-rapor.pdf", "application/pdf", key=key
    )


def search_screen(predictor) -> None:
    st.write(
        "Hedef dayanım için bu kalitede **geçmişte birlikte kaydedilmiş** proses ayarlarını "
        "sıralar. Yeni ayar türetmez."
    )
    grade = st.selectbox(LABELS["grade"], predictor.grades, key="search-grade")
    typical = predictor.typical(grade)
    with st.form(f"search-{grade}", border=False):
        limits = {}
        columns = st.columns(4)
        for position, (name, title) in enumerate(TARGET_NAMES.items()):
            limits[name] = [
                columns[2 * position + side].number_input(
                    f"{title} {word} (MPa)", 0.0, None, None, 10.0, "%.0f",
                    key=f"search-{name}-{word}", placeholder="sınır yok",
                )
                for side, word in enumerate(("en az", "en çok"))
            ]  # fmt: skip
        with st.expander("Kimyasal bileşim (%)"):
            chemistry = chemistry_fields(f"search-{grade}", typical)
        if st.form_submit_button("Ayarları sırala", type="primary"):
            st.session_state["search"] = (grade, limits, chemistry)
    if st.session_state.get("search", (None,))[0] != grade:
        return
    _, limits, chemistry = st.session_state["search"]
    if not positive(chemistry, ("c", "mn")):
        return
    recipe = typical.model_copy(update=chemistry)
    try:
        targets = {name: Target(*limits[name]) for name in TARGET_NAMES}
        found = predictor.find_settings(recipe, **targets)
    except ValueError as error:
        st.error(str(error))
        return
    show_settings(predictor, recipe, found, targets)


def show_settings(predictor, recipe: PipeInputs, found, targets: dict[str, Target]) -> None:
    if found.empty:
        st.error("Bu kalitede kayıtlı ayar yok.")
        return
    margins = predictor.margins(recipe.grade)
    for name, title in TARGET_NAMES.items():
        if targets[name].is_too_narrow(margins[name]):
            st.warning(
                f"{title} hedefi çok dar. Hata payı ±{margins[name]:.0f} MPa olduğundan hiçbir "
                "ayar hedefi hata payıyla birlikte sağlayamaz."
            )
    counts = found["status"].value_counts()
    safe, reached, unseen = (int(counts.get(name, 0)) for name in (SAFE, REACHED, UNSEEN))
    summary = f"Kayıtlı {len(found)} ayar incelendi. "
    if safe:
        st.success(f"{summary}{safe} tanesi hata payıyla birlikte hedefte.")
    elif reached:
        st.warning(
            f"{summary}{reached} tanesinde tahmin hedefte, ama hiçbirinde aralığın tamamı hedefte "
            "değil. Hedefi kaçırma riski var."
        )
    else:
        st.error(f"{summary}Hiçbirinde tahmin hedefe girmiyor. En yakınlar aşağıda.")
    if unseen:
        st.warning(
            f"{unseen} ayar için bu kimyaya yakın kayıt yok. Bunlar sona alındı, "
            "tahminleri dayanaksızdır."
        )
    shown = found.head(15)
    table = shown[["status", *SETTING, "records", "orders"]].copy()
    for name, title in TARGET_NAMES.items():
        table[f"{title} dayanımı tahmini"] = [
            f"{value:.0f} ± {margins[name]:.0f}" for value in shown[name]
        ]
        table[f"{title} ölçüm ort."] = shown[f"measured_{name}"].round()
    names = LABELS | {"status": "Durum", "records": "Kayıt", "orders": "Sipariş"}
    st.dataframe(table.rename(columns=names), hide_index=True)
    st.caption(
        "Önce duruma, sonra ayarın kaç siparişte kullanıldığına göre sıralanır; ilk satır en iyi "
        "ayar demek değildir. Uzama, doğrusallık ve ölçü toleransı hesaba katılmaz. Sç.Def ve "
        "makine ürün ölçüsüne bağlı olabilir. Fırın sıcaklığının tek başına etkisi bu veride "
        "ayırt edilemiyor. Ölçüm ortalaması, geçmiş boruların kendi kimyasıyla elde edilmiştir."
    )
    st.caption(f"{MISSING_INPUTS} {NOT_A_LIMIT}")
    position = st.selectbox(
        "İncelenecek ayar",
        range(len(shown)),
        format_func=lambda i: " · ".join(str(shown.iloc[i][name]) for name in SETTING),
    )
    chosen = recipe.model_copy(update=shown.iloc[position][list(SETTING)].to_dict())
    result, explanation = predictor.predict(chosen), predictor.explain(chosen)
    for warning in result.warnings:
        st.warning(warning)
    others = found[found["status"].isin([SAFE, REACHED])]
    others = others.drop(index=shown.index[position], errors="ignore").head(3)
    text = describe(chosen, result, explanation)
    download_report(predictor, chosen, result, explanation, text, others, "search-pdf", targets)


def data_screen(predictor) -> None:
    st.write(
        "Firma biçimindeki bir Excel dosyasını denetler. Dosya bu bilgisayardan çıkmaz, "
        "hiçbir kayıt değiştirilmez veya silinmez."
    )
    st.download_button("Boş şablonu indir", empty_workbook(), "steelpipe-sablon.xlsx")
    file = st.file_uploader("Excel dosyası (.xlsx)", type="xlsx")
    if file is None:
        return
    try:
        check = predictor.check_workbook(file.getvalue())
    except DataError:
        st.error("Dosya okunamadı. Sütun adları ve sıraları boş şablonla aynı olmalı.")
        return
    counts = check.findings.groupby("Önem")["Excel satırı"].nunique()
    for column, (title, value) in zip(
        st.columns(3),
        (
            ("Kayıt", check.records),
            ("Hatalı kayıt", counts.get("Hata", 0)),
            ("Uyarılı kayıt", counts.get("Uyarı", 0)),
        ),
        strict=True,
    ):
        column.metric(title, int(value))
    st.subheader("Bulgular")
    notes = int((check.findings["Önem"] == "Bilgi").sum())
    with_info = st.toggle(f"Bilgi notlarını da göster ({notes})")
    findings = check.findings
    if not with_info:
        findings = findings[findings["Önem"] != "Bilgi"]
    if findings.empty:
        hidden = "" if with_info or not notes else f" {notes} bilgi notu gizli."
        st.info(f"Hata veya uyarı bulunmadı.{hidden}")
    else:
        st.dataframe(findings, hide_index=True)
    st.subheader("Ölçüm ve tahmin")
    st.caption("Model bu kayıtlarla eğitildiyse tahminler olduğundan iyi görünür.")
    st.dataframe(check.estimates, hide_index=True)


def trust_screen(predictor) -> None:
    info = predictor.info
    st.write(
        f"Sonuçlar **yeni siparişleri** taklit eden testten gelir: aynı siparişin kayıtları hiçbir "
        f"zaman hem eğitimde hem testte yer almaz. {info['records']} kayıt, 5 kat, 10 tekrar. "
        "Modeller aynı kayıtlarla seçildi; bu yüzden sonuçlar bağımsız bir son test değildir."
    )
    for name, title in TARGET_NAMES.items():
        st.header(f"{title} dayanımı")
        used, part = info["evaluated_as"][name], info["comparison"][name]
        scores = part["models"][used]
        metrics = (
            ("Ortalama mutlak hata", f"{number(scores['mae'])} MPa"),
            ("RMSE (hedef ≤ 30)", f"{number(scores['rmse'])} MPa"),
            ("R² (hedef ≥ 0,85)", number(scores["r2"], 2)),
            ("%90 aralığın ölçülen kapsaması",
             f"%{100 * info['coverage'][name]['overall']['coverage']:.0f}"),
        )  # fmt: skip
        st.markdown(f"Kullanılan model: **{MODEL_NAMES.get(used, used)}**")
        for column, (label, value) in zip(st.columns(4), metrics, strict=True):
            column.metric(label, value)
        if info["status"] == "demo":
            st.info("Yapay veriyle hesaplandı. Bu sayılar proje sonucu değildir.")
        elif scores["r2"] >= 0.85 and scores["rmse"] <= 30:
            st.success("Başlangıçta konan iki başarı hedefi de tutuyor.")
        else:
            st.warning(
                f"Başlangıçta konan başarı hedefleri tutmuyor. Aynı girdilerle yapılan testler "
                f"bile {number(part['noise']['sd'], 0)} MPa standart sapma gösteriyor; mevcut "
                f"girdilerle R² tavanı yaklaşık {number(part['noise']['r2_ceiling'], 2)}."
            )
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("**Karşılaştırılan modeller**")
            st.dataframe(
                [
                    {
                        "Model": MODEL_NAMES.get(model, model),
                        "MAE": number(values["mae"]),
                        "MAE %95 aralığı": "–".join(
                            number(v) for v in values["interval_95"]["mae"]
                        ),
                        "RMSE": number(values["rmse"]),
                        "R²": number(values["r2"], 2),
                    }
                    for model, values in part["models"].items()
                ],
                hide_index=True,
            )
            st.markdown("**Kalite bazında hata**")
            st.dataframe(
                [
                    {
                        "Sac kalite": grade,
                        "Kayıt": values["records"],
                        "MAE (MPa)": number(values["mae"]),
                        "Hata payı (MPa)": f"±{info['error_margins'][name]['by_grade'][grade]:.0f}",
                        "Kapsama": f"%{100 * info['coverage'][name][grade]['coverage']:.0f}",
                    }
                    for grade, values in scores["mae_by_grade"].items()
                ],
                hide_index=True,
            )
        with right:
            st.markdown("**Tahmine ortalama katkı (SHAP, MPa)**")
            st.caption(
                "Elementler ve Ceq kayıtlarda birlikte değiştiği için tek toplamdır. "
                "Katkı, neden-sonuç kanıtı değildir."
            )
            largest = dict(list(info["importance"][name].items())[:10])
            st.plotly_chart(
                bars(largest, signed=False), config={"displayModeBar": False}, key=f"imp-{name}"
            )
    st.info(
        f"{MISSING_INPUTS} Ölçülen kapsama olağan yeni siparişler içindir. Kimyası hiç "
        "kaydedilmemiş dökümlerde gerçek değer aralığın dışına daha sık çıkar."
    )
    st.caption(
        f"Deney {info['experiment']}, veri {info['data_sha256'][:8]}. Rastgele bölünmeyle alınan "
        "eski sonuçlar daha iyi görünür, çünkü test kayıtlarının çoğunun siparişi eğitimde de "
        "vardır."
    )


SCREENS = {
    "Tahmin": predict_screen,
    "Hedefe göre ayar ara": search_screen,
    "Dosya kontrolü": data_screen,
    "Model güveni": trust_screen,
}

st.title("Çelik boru dayanım tahmini")
try:
    loaded = service()
except DataError as error:
    st.error(f"Model yüklenemedi: {error}")
    st.stop()
labels = {"reference": "**Geçici model.** ", "demo": "**Demo, yapay veri.** "}
st.info(f"{labels.get(loaded.info['status'], '')}{NOT_APPROVED}")
screen = st.sidebar.radio("Ekran", list(SCREENS), key="screen")
SCREENS[screen](loaded)
