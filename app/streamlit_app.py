"""Streamlit interface. Run: streamlit run app/streamlit_app.py"""

import plotly.graph_objects as go
import streamlit as st

from steelpipe.data import intake
from steelpipe.data.contract import DataError
from steelpipe.narrative.column_mapper import propose
from steelpipe.narrative.dataset_report import CAVEAT, describe_dataset, issues
from steelpipe.narrative.ollama_client import reword
from steelpipe.narrative.template import TARGET_NAMES, describe
from steelpipe.recipe.search import REACHED, SAFE, SETTING, UNSEEN, Target
from steelpipe.report.a4 import build_report
from steelpipe.service import (
    FILE_LABELS,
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


NO_FIELD = "Kullanma"
SOURCES = {"rule": "Kural", "model": "Dil modeli önerisi, doğrulayın", "user": "Siz"}


def new_data_screen(predictor) -> None:
    st.write(
        "Sütunları farklı olan bir CSV veya Excel tablosunu tanır ve firma kayıtlarıyla "
        "karşılaştırır. Dosya bu bilgisayardan çıkmaz, modele eklenmez ve değiştirilmez."
    )
    file = st.file_uploader("Veri seti (.csv, .xlsx)", type=["csv", "xlsx"], key="new-data")
    if file is None:
        return
    if st.session_state.get("new-data-id") != file.file_id:
        st.session_state["new-data-id"] = file.file_id
        for key in ("proposed", "dataset-comment"):
            st.session_state.pop(key, None)
    try:
        table = intake.read_table(file.getvalue(), file.name)
    except DataError:
        st.error("Dosya okunamadı. Başlık satırı olan tek bir tablo gerekiyor.")
        return
    facts = intake.profile(table.frame)
    matches = intake.recognise(facts)
    for note in table.notes:
        st.caption(note)
    st.subheader("1. Sütunları doğrulayın")
    st.caption(
        "Kurallar yalnız bilinen başlıkları eşleştirir. Boş kalanlar için yerel dil modelinden "
        "öneri isteyebilirsiniz; modele yalnız başlıklar ve değer aralıkları gider."
    )
    taken = {match.field for match in matches.values()}
    if st.button("Kalan sütunlar için yerel modelden öneri iste"):
        with st.spinner("Yerel model inceliyor…"):
            found = propose(facts.drop(index=list(matches)), taken)
        if found is None:
            st.warning("Yerel dil modeli yanıt vermedi. Sütunları elle seçebilirsiniz.")
        else:
            st.session_state["proposed"] = found
            if not found:
                st.info("Model yeni bir eşleşme önermedi.")
    for column, field in st.session_state.get("proposed", {}).items():
        unit, _, note = intake.unit_of(field, column, facts.loc[column])
        matches[column] = intake.Match(field, unit, "model", note)
    chosen = edit_matches(facts, matches)
    # A new file or a new proposal needs a new confirmation.
    version = f"confirmed-{file.file_id}-{len(matches)}"
    if chosen is None or not st.checkbox("Eşleştirmeyi ve birimleri kontrol ettim", key=version):
        return
    show_compatibility(predictor, table, chosen)


def edit_matches(facts, matches: dict) -> dict | None:
    """Let the user correct every match; None while the choices contradict each other."""
    fields = {FILE_LABELS[name]: name for name in intake.ALIASES}
    units = [unit for kind in intake.UNITS.values() for unit in kind]
    rows = []
    for column, values in facts.iterrows():
        match = matches.get(column)
        numeric = values["numeric"] >= 0.5
        rows.append(
            {
                "Sütun": column,
                "Alan": FILE_LABELS[match.field] if match else NO_FIELD,
                "Birim": (match.unit or None) if match else None,
                "Kaynak": SOURCES[match.source] if match else "",
                "En az": values["min"] if numeric else None,
                "Ortanca": values["median"] if numeric else None,
                "En çok": values["max"] if numeric else None,
                "Boş": f"%{100 * values['missing']:.0f}",
                "Sayı değil": f"%{100 * (1 - values['numeric']):.0f}" if numeric else "",
                "Not": match.note if match else "",
            }
        )
    edited = st.data_editor(
        rows,
        hide_index=True,
        disabled=["Sütun", "Kaynak", "En az", "Ortanca", "En çok", "Boş", "Sayı değil", "Not"],
        column_config={
            "Alan": st.column_config.SelectboxColumn(options=[NO_FIELD, *fields], required=True),
            "Birim": st.column_config.SelectboxColumn(options=units),
        },
        key=f"matches-{st.session_state['new-data-id']}-{len(matches)}",
    )
    chosen, problems = {}, []
    for row in edited:
        if row["Alan"] == NO_FIELD:
            continue
        field = fields[row["Alan"]]
        kind, unit = intake.quantity(field), row["Birim"] or ""
        if unit and kind and unit not in intake.UNITS[kind]:
            problems.append(f"{row['Sütun']}: {unit}, {row['Alan']} için uygun bir birim değil.")
        if kind and not unit:
            st.warning(f"{row['Sütun']}: birim seçilmezse bu sütun hesaba katılmaz.")
        chosen[row["Sütun"]] = intake.Match(field, unit if kind else None, "user")
    names = [match.field for match in chosen.values()]
    problems += [
        f"{FILE_LABELS[name]} birden fazla sütuna verildi."
        for name in dict.fromkeys(names)
        if names.count(name) > 1
    ]
    for problem in problems:
        st.error(problem)
    return None if problems else chosen


def show_compatibility(predictor, table, matches: dict) -> None:
    result = predictor.compare_table(table, matches)
    st.subheader("2. Firma verisiyle karşılaştırma")
    show = {
        "direct": st.success, "conditional": st.info, "transfer": st.warning,
        "reference": st.warning, "unsuitable": st.error,
    }[result.level]  # fmt: skip
    show(f"Ön eleme sonucu: **{intake.LEVELS[result.level]}**")
    st.caption(CAVEAT)
    for column, (title, value) in zip(
        st.columns(4),
        (
            ("Kayıt", result.records),
            ("Kimyası ve dayanımı olan", result.usable),
            ("Farklı kimya", result.recipes),
            ("Kimyası firmaya yakın", f"%{100 * result.near_share:.0f}"),
        ),
        strict=True,
    ):
        column.metric(title, value)
    problems = issues(result, matches)
    if problems:
        st.markdown("**Uyumluluk sorunları**")
        st.markdown("\n".join(f"- {problem}" for problem in problems))
    ranges = result.ranges[result.ranges["records"] > 0]
    st.dataframe(
        [
            {
                "Alan": FILE_LABELS[name],
                "Kayıt": int(row["records"]),
                "Dosyada": f"{row['min']:g}–{row['max']:g}".replace(".", ","),
                "Firmada": f"{row['company_min']:g}–{row['company_max']:g}".replace(".", ","),
                "Firma aralığında": f"%{100 * row['inside']:.0f}",
            }
            for name, row in ranges.iterrows()
        ],
        hide_index=True,
    )
    st.caption(NOT_A_LIMIT)
    text = describe_dataset(result, matches)
    st.markdown("**Özet**")
    st.write(text)
    if st.button("Özeti yerel dil modeliyle yeniden yaz"):
        with st.spinner("Yerel model yazıyor…"):
            reply = reword(text, {}, keep=(intake.LEVELS[result.level],))
            st.session_state["dataset-comment"] = (text, reply or "")
    source, comment = st.session_state.get("dataset-comment", ("", ""))
    if source == text and comment:
        st.info(comment)
        st.caption("Dil modeli yazdı, sayıları denetlendi. Esas olan üstteki metindir.")
    elif source == text:
        st.caption("Dil modeli kapalı veya yanıtı denetimi geçmedi. Üstteki metin geçerlidir.")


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
    "Yeni veri seti": new_data_screen,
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
