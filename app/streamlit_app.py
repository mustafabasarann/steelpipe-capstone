"""SteelPipe Capstone — Streamlit MVP Decision Support Interface.

Owner: Mustafa (app/streamlit_app.py).
Strictly read-only: NEVER retrains models at runtime. Loads precomputed metrics
from ``artifacts/metrics/`` and persisted models from ``artifacts/models/``.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Ensure repository root is importable when launched via `streamlit run app/streamlit_app.py`
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.steelpipe.config import (  # noqa: E402
    CEQ_COLUMN,
    CEQ_FORMULA_EXPR,
    CHEMICAL_COLUMNS,
    GRADE_COLUMN,
    GROUP_COLUMN,
    METRICS_DIR,
    MODEL_NUMERIC_FEATURES,
    MODELS_DIR,
    PROCESS_NUMERIC_COLUMNS,
    RAW_NUMERIC_FEATURES,
    REFERENCE_BENCHMARKS,
    STRAIGHTENING_COLUMN,
    TARGET_TENSILE,
    TARGET_YIELD,
)
from src.steelpipe.data_loader import load_validated_data  # noqa: E402
from src.steelpipe.features import add_engineered_features, compute_iiw_ceq  # noqa: E402
from src.steelpipe.models import FINAL_MODEL_FILENAMES, load_model  # noqa: E402

DISCLAIMER_TEXT = (
    "Erken aşama mühendislik karar desteği içindir; fiziksel çekme/akma "
    "testlerinin yerine geçmez. Gözlenen fırın aralıkları firma onaylı "
    "işletme limiti değildir."
)

MODEL_LABELS: dict[str, str] = {
    "dummy": "Dummy (Mean)",
    "ridge": "Ridge (Linear)",
    "random_forest": "Random Forest",
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
}

PROTOCOL_LABELS: dict[str, str] = {
    "random_kfold": "Random 5-Fold KFold",
    "group_kfold": "Sipariş 5-Fold GroupKFold",
}

# Chart colors with contrast on both light and dark plot backgrounds.
CHART_BLUE = "#407bb0"
CHART_RED = "#d14b4f"
CHART_AMBER = "#d97706"

REQUIRED_ARTIFACTS: dict[str, Path] = {
    "schema_report.json": METRICS_DIR / "schema_report.json",
    "cv_comparison.csv": METRICS_DIR / "cv_comparison.csv",
    "grade_errors.csv": METRICS_DIR / "grade_errors.csv",
    "anomalies.csv": METRICS_DIR / "anomalies.csv",
    "split_manifest.json": METRICS_DIR / "split_manifest.json",
    FINAL_MODEL_FILENAMES[TARGET_TENSILE]: MODELS_DIR / FINAL_MODEL_FILENAMES[TARGET_TENSILE],
    FINAL_MODEL_FILENAMES[TARGET_YIELD]: MODELS_DIR / FINAL_MODEL_FILENAMES[TARGET_YIELD],
}


def check_missing_artifacts() -> list[str]:
    """Return names of required precomputed artifact files that are missing."""
    return [name for name, path in REQUIRED_ARTIFACTS.items() if not path.is_file()]


@st.cache_data(show_spinner=False)
def load_json_artifact(path_str: str) -> dict[str, Any]:
    """Load a UTF-8 JSON file from artifacts."""
    return json.loads(Path(path_str).read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_csv_artifact(path_str: str) -> pd.DataFrame:
    """Load a CSV artifact while keeping string columns clean."""
    df = pd.read_csv(Path(path_str), encoding="utf-8-sig")
    for col in (GRADE_COLUMN, GROUP_COLUMN, "Stok no"):
        if col in df.columns:
            df[col] = df[col].astype(str)
    return df


@st.cache_data(show_spinner=False)
def load_readonly_excel_summary() -> tuple[pd.DataFrame, dict[str, tuple[float, float, float]]]:
    """Load read-only Excel data (with IIW Ceq) and observed numeric min/median/max ranges."""
    df_raw, _ = load_validated_data(strict=True)
    df_enriched = add_engineered_features(df_raw)
    ranges: dict[str, tuple[float, float, float]] = {}
    for col in MODEL_NUMERIC_FEATURES:
        series = df_enriched[col].astype(float)
        ranges[col] = (float(series.min()), float(series.median()), float(series.max()))
    return df_enriched, ranges


@st.cache_resource(show_spinner=False)
def load_saved_models() -> tuple[Any, Any]:
    """Load pre-trained Tensile and Yield XGBoost pipelines from artifacts/models/."""
    tensile_model = load_model(MODELS_DIR / FINAL_MODEL_FILENAMES[TARGET_TENSILE])
    yield_model = load_model(MODELS_DIR / FINAL_MODEL_FILENAMES[TARGET_YIELD])
    return tensile_model, yield_model


def check_out_of_range_values(
    input_row: pd.DataFrame,
    observed_ranges: dict[str, tuple[float, float, float]],
) -> list[dict[str, Any]]:
    """Compare entered numeric features and derived Ceq against observed dataset min-max."""
    warnings_list: list[dict[str, Any]] = []
    for col in MODEL_NUMERIC_FEATURES:
        if col not in input_row.columns or col not in observed_ranges:
            continue
        val = float(input_row.iloc[0][col])
        obs_min, _, obs_max = observed_ranges[col]
        if val < obs_min or val > obs_max:
            direction = "altında" if val < obs_min else "üstünde"
            warnings_list.append(
                {
                    "Özellik": col,
                    "Girilen Değer": round(val, 4),
                    "Gözlenen Min": round(obs_min, 4),
                    "Gözlenen Maks": round(obs_max, 4),
                    "Durum": f"Gözlenen aralığın {direction}",
                }
            )
    return warnings_list


def apply_corporate_styles() -> None:
    """Style banners and keep metric text readable in narrow columns."""
    st.markdown(
        """
        <style>
        .steel-header {
            padding: 1rem 1.25rem;
            border-radius: 0.6rem;
            background: linear-gradient(135deg, #0f2537 0%, #1d3f5e 100%);
            color: #ffffff;
            margin-bottom: 0.9rem;
        }
        .steel-header h1 {
            margin: 0;
            font-size: 1.65rem;
            font-weight: 700;
            color: #ffffff;
        }
        .steel-header p {
            margin: 0.3rem 0 0 0;
            font-size: 0.92rem;
            color: #dbe7f3;
        }
        .disclaimer-banner {
            padding: 0.75rem 1rem;
            border-left: 4px solid #d97706;
            background-color: #fffbeb;
            color: #78350f;
            border-radius: 0.35rem;
            font-size: 0.9rem;
            margin-bottom: 1rem;
        }
        [data-testid="stMetric"] .stMarkdownEllipsis,
        [data-testid="stMetric"] .stMarkdownEllipsis p {
            white-space: normal;
            overflow-wrap: anywhere;
            text-overflow: clip;
        }
        [data-testid="stMetricValue"] [data-testid="stMarkdownContainer"] {
            font-size: clamp(1.375rem, 2.2vw, 2rem);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(
    schema_report: dict[str, Any],
    split_manifest: dict[str, Any],
) -> None:
    """Render persistent disclaimer and pipeline provenance in the sidebar."""
    with st.sidebar:
        st.markdown("### SteelPipe Karar Destek")
        st.warning(DISCLAIMER_TEXT, icon="⚠️")

        st.markdown("---")
        st.markdown("#### Doğrulanmış Çıktı Özeti")
        st.caption(
            f"**Veri kaynağı:** `{schema_report['source_path']}`  \n"
            f"**Sayfa / Başlık:** `{schema_report['sheet_name']}` (satır indeksi `{schema_report['header_row_index']}`)  \n"
            f"**Kayıt / Sipariş:** `{schema_report['n_rows']}` kayıt · `{schema_report['n_unique_orders']}` sipariş  \n"
            f"**CV Protokolü:** `{split_manifest['config']['n_splits']}`-Fold (`seed={split_manifest['config']['random_state']}`)  \n"
            f"**Ceq Formülü (IIW):** `{CEQ_FORMULA_EXPR}`"
        )

        group_folds = split_manifest["protocols"]["group_kfold"]["folds"]
        all_zero_overlap = all(bool(f["zero_group_overlap"]) for f in group_folds)
        if all_zero_overlap:
            st.success("GroupKFold sipariş çakışması: 0 (eğitim ve doğrulama kümeleri ayrık)")

        st.markdown("---")
        st.caption(
            "Model eğitimi arayüzde yapılmaz. Çıktıları yenilemek için "
            "`python -m src.steelpipe.cli run-all` komutunu çalıştırın."
        )


def render_tab_data_summary(
    schema_report: dict[str, Any],
    df_excel: pd.DataFrame,
) -> None:
    """Tab 1: Dataset & schema overview, steel grades, cross-tab, target histograms."""
    st.subheader("Veri & Şema Özeti")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Toplam Kayıt", f"{schema_report['n_rows']:,}", border=True)
    c2.metric("Benzersiz Sipariş", f"{schema_report['n_unique_orders']:,}", border=True)
    c3.metric("Çelik Kalitesi", f"{schema_report['n_unique_grades']:,}", border=True)
    c4.metric(
        "Doğrultma Mak. Boş",
        f"{schema_report['straightening_missing_count']} / {schema_report['n_rows']}",
        delta=f"%{schema_report['straightening_missing_rate'] * 100:.2f} (model dışı)",
        delta_color="off",
        border=True,
    )
    c5.metric("Akma ≥ Çekme İhlali", str(schema_report["yield_ge_tensile_count"]), border=True)

    st.caption(
        "Ham Excel dosyası salt-okunur olarak okunmuştur. 19 ham sütunun 18'inde eksik değer 0'dır; "
        "`Doğrultma Mak.` (%60.98 eksik) ve kimlik sütunları (`Sipariş`, `Stok no`) model girdisi dışında bırakılmıştır."
    )

    left_col, right_col = st.columns([1.15, 1.0])

    with left_col:
        st.markdown("#### En Sık Çelik Kaliteleri (`Sac kalite`)")
        grade_counts = (
            df_excel[GRADE_COLUMN]
            .value_counts()
            .reset_index()
        )
        grade_counts.columns = [GRADE_COLUMN, "Kayıt Sayısı"]
        top_n = st.slider(
            "Gösterilecek kalite sayısı",
            min_value=6,
            max_value=int(len(grade_counts)),
            value=min(10, int(len(grade_counts))),
            key="tab1_top_grades",
        )
        fig_grades = px.bar(
            grade_counts.head(top_n),
            x=GRADE_COLUMN,
            y="Kayıt Sayısı",
            text="Kayıt Sayısı",
            color_discrete_sequence=[CHART_BLUE],
        )
        fig_grades.update_traces(textposition="outside")
        fig_grades.update_layout(
            xaxis_title="Çelik Kalitesi",
            yaxis_title="Kayıt Sayısı",
            margin=dict(t=20, b=20, l=20, r=20),
            height=360,
        )
        st.plotly_chart(fig_grades, width="stretch")

    with right_col:
        st.markdown("#### `Doğrultma Mak.` vs `Soğuk Çek. Mak.` Çapraz Tablosu")
        straightening_labeled = df_excel[STRAIGHTENING_COLUMN].fillna("Boş / Eksik (508)")
        ct = pd.crosstab(
            df_excel["Soğuk Çek. Mak."],
            straightening_labeled,
            margins=True,
            margins_name="Toplam",
        )
        st.dataframe(ct, width="stretch")
        st.info(
            "508 eksik `Doğrultma Mak.` kaydının 504'ü entegre soğuk çekim hatlarında "
            "(`Entegre - 1`, `Otomotiv Tesisi - Entegre - 2`, `Otomotiv Tesisi - Entegre - 3`) toplanmıştır.",
            icon="ℹ️",
        )

    st.markdown("#### Hedef Değişken Dağılımları (`Çekme` ve `Akma`)")
    h1, h2 = st.columns(2)
    with h1:
        t_vals = df_excel[TARGET_TENSILE].astype(float)
        fig_t = px.histogram(
            df_excel,
            x=TARGET_TENSILE,
            nbins=30,
            color_discrete_sequence=[CHART_BLUE],
            title=f"{TARGET_TENSILE} Dağılımı (Min: {t_vals.min():.1f} · Medyan: {t_vals.median():.1f} · Maks: {t_vals.max():.1f} MPa)",
        )
        fig_t.update_layout(
            xaxis_title="Çekme Dayanımı (MPa)",
            yaxis_title="Frekans",
            margin=dict(t=45, b=20, l=20, r=20),
            height=330,
        )
        st.plotly_chart(fig_t, width="stretch")

    with h2:
        y_vals = df_excel[TARGET_YIELD].astype(float)
        fig_y = px.histogram(
            df_excel,
            x=TARGET_YIELD,
            nbins=30,
            color_discrete_sequence=["#0f766e"],
            title=f"{TARGET_YIELD} Dağılımı (Min: {y_vals.min():.1f} · Medyan: {y_vals.median():.1f} · Maks: {y_vals.max():.1f} MPa)",
        )
        fig_y.update_layout(
            xaxis_title="Akma Dayanımı (MPa)",
            yaxis_title="Frekans",
            margin=dict(t=45, b=20, l=20, r=20),
            height=330,
        )
        st.plotly_chart(fig_y, width="stretch")


def _build_cv_r2_figure(cv_df: pd.DataFrame, target_col: str) -> go.Figure:
    """Create side-by-side Random KFold vs Sipariş GroupKFold R² chart with R²=0.85 reference."""
    sub = cv_df[cv_df["target"] == target_col].copy()
    sub["Model"] = sub["model"].map(lambda m: MODEL_LABELS.get(m, m))
    sub["Protokol"] = sub["protocol"].map(lambda p: PROTOCOL_LABELS.get(p, p))

    fig = px.bar(
        sub,
        x="Model",
        y="r2_mean",
        color="Protokol",
        barmode="group",
        error_y="r2_std",
        text=sub["r2_mean"].map(lambda v: f"{v:.3f}"),
        color_discrete_map={
            PROTOCOL_LABELS["random_kfold"]: CHART_BLUE,
            PROTOCOL_LABELS["group_kfold"]: CHART_AMBER,
        },
        title=f"{target_col} — Random KFold vs Sipariş GroupKFold (R²)",
    )
    r2_ref = REFERENCE_BENCHMARKS["r2_min"]
    fig.add_hline(
        y=r2_ref,
        line_dash="dash",
        line_color=CHART_RED,
        annotation_text=f"Referans Eşik R² = {r2_ref:.2f}",
        annotation_position="top left",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        xaxis_title="Model",
        yaxis_title="5-Fold Ortalama R²",
        yaxis=dict(range=[-0.12, 1.08]),
        legend_title="Doğrulama Protokolü",
        margin=dict(t=55, b=20, l=20, r=20),
        height=400,
    )
    return fig


def render_tab_validation(
    cv_df: pd.DataFrame,
    grade_errors_df: pd.DataFrame,
    split_manifest: dict[str, Any],
) -> None:
    """Tab 2: Model benchmark comparison (Random KFold vs GroupKFold) and top-6 grade MAE."""
    st.subheader("Doğrulama & Model Kıyası")

    ds_meta = split_manifest["dataset"]
    cfg_meta = split_manifest["config"]
    st.caption(
        f"Aynı `{ds_meta['n_rows']}` kayıt üzerinde `{cfg_meta['n_splits']}`-Fold Random KFold (`seed={cfg_meta['random_state']}`) "
        f"ve `{ds_meta['group_column']}` (`{ds_meta['n_unique_groups']}` grup) tabanlı GroupKFold kıyaslanmıştır. "
        "Ön işleme adımları her katlamada yalnızca eğitim kümesine fit edilmiştir."
    )

    col_t, col_y = st.columns(2)
    with col_t:
        st.plotly_chart(_build_cv_r2_figure(cv_df, TARGET_TENSILE), width="stretch")
    with col_y:
        st.plotly_chart(_build_cv_r2_figure(cv_df, TARGET_YIELD), width="stretch")

    st.markdown("#### Basit Referanslar (`Dummy` / `Ridge`) vs Ağaç Modelleri (`RF` / `XGBoost` / `LightGBM`)")
    display_df = cv_df.copy()
    display_df["Protokol"] = display_df["protocol"].map(lambda p: PROTOCOL_LABELS.get(p, p))
    display_df["Model"] = display_df["model"].map(lambda m: MODEL_LABELS.get(m, m))
    display_df["R² (Ort ± Std)"] = display_df.apply(
        lambda r: f"{r['r2_mean']:.4f} ± {r['r2_std']:.4f}", axis=1
    )
    display_df["MAE (MPa)"] = display_df.apply(
        lambda r: f"{r['mae_mean']:.2f} ± {r['mae_std']:.2f}", axis=1
    )
    display_df["RMSE (MPa)"] = display_df.apply(
        lambda r: f"{r['rmse_mean']:.2f} ± {r['rmse_std']:.2f}", axis=1
    )
    table_cols = ["Protokol", "target", "Model", "R² (Ort ± Std)", "MAE (MPa)", "RMSE (MPa)"]
    st.dataframe(
        display_df[table_cols].rename(columns={"target": "Hedef"}),
        width="stretch",
        hide_index=True,
    )

    st.markdown("---")
    st.markdown("#### En Sık 6 Çelik Kalitesi Bazında Hata Analizi (`XGBoost`, Sipariş GroupKFold OOF)")
    grade_plot_df = grade_errors_df.copy()
    grade_plot_df["Kalite (n)"] = grade_plot_df.apply(
        lambda r: f"{r[GRADE_COLUMN]} (n={int(r['n'])})", axis=1
    )
    melted = grade_plot_df.melt(
        id_vars=["Kalite (n)"],
        value_vars=["tensile_mae", "yield_mae"],
        var_name="Hedef",
        value_name="MAE (MPa)",
    )
    melted["Hedef"] = melted["Hedef"].map(
        {"tensile_mae": "Çekme MAE (MPa)", "yield_mae": "Akma MAE (MPa)"}
    )

    fig_grade = px.bar(
        melted,
        x="Kalite (n)",
        y="MAE (MPa)",
        color="Hedef",
        barmode="group",
        text=melted["MAE (MPa)"].map(lambda v: f"{v:.1f}"),
        color_discrete_map={
            "Çekme MAE (MPa)": CHART_BLUE,
            "Akma MAE (MPa)": CHART_RED,
        },
        title="En Sık 6 Çelik Kalitesinde GroupKFold OOF Ortalama Mutlak Hata (MAE)",
    )
    fig_grade.update_traces(textposition="outside")
    fig_grade.update_layout(
        xaxis_title="Çelik Kalitesi (Kayıt Sayısı)",
        yaxis_title="MAE (MPa)",
        margin=dict(t=50, b=20, l=20, r=20),
        height=380,
    )
    st.plotly_chart(fig_grade, width="stretch")

    st.dataframe(
        grade_errors_df.rename(
            columns={
                GRADE_COLUMN: "Sac kalite",
                "n": "Kayıt (n)",
                "share_pct": "Pay (%)",
                "tensile_mae": "Çekme MAE (MPa)",
                "tensile_rmse": "Çekme RMSE (MPa)",
                "yield_mae": "Akma MAE (MPa)",
                "yield_rmse": "Akma RMSE (MPa)",
            }
        ),
        width="stretch",
        hide_index=True,
    )


def render_tab_anomalies(anomalies_df: pd.DataFrame) -> None:
    """Tab 3: Non-destructive Isolation Forest anomaly review and filtering."""
    st.subheader("Anomali İnceleme (Isolation Forest)")

    df = anomalies_df.copy()
    df["anomaly_flag"] = df["anomaly_flag"].astype(bool)
    total_rows = int(len(df))
    flagged_count = int(df["anomaly_flag"].sum())
    flagged_rate = 100.0 * flagged_count / total_rows if total_rows > 0 else 0.0
    max_score = float(df["anomaly_score"].max())

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Toplam İncelenen Kayıt", f"{total_rows:,}", border=True)
    k2.metric(
        "Bayraklanan Anomali",
        f"{flagged_count} / {total_rows}",
        delta=f"%{flagged_rate:.2f}",
        delta_color="off",
        border=True,
    )
    k3.metric(
        "Otomatik Silinen Kayıt",
        "0",
        delta="Silme yok · Yalnızca uyarı",
        delta_color="off",
        border=True,
    )
    k4.metric("En Yüksek Anomali Skoru", f"{max_score:.4f}", border=True)

    st.caption(
        "Isolation Forest yalnızca şüpheli kayıtları bayraklar ve skorlar (`anomaly_score > 0` bayraklı kayıtları "
        "gösterir; yüksek skor daha güçlü anomali şüphesi anlamına gelir). Hiçbir kayıt otomatik olarak silinmez."
    )

    plot_df = df.copy()
    plot_df["Durum"] = plot_df["anomaly_flag"].map(
        {True: "Bayraklı Anomali", False: "Normal Kayıt"}
    )
    fig_anom = px.histogram(
        plot_df,
        x="anomaly_score",
        color="Durum",
        nbins=40,
        barmode="overlay",
        opacity=0.8,
        color_discrete_map={
            "Normal Kayıt": CHART_BLUE,
            "Bayraklı Anomali": CHART_RED,
        },
        title="Anomali Skoru Dağılımı (Normal vs Bayraklı Kayıtlar)",
    )
    fig_anom.add_vline(
        x=0.0,
        line_dash="dash",
        line_color=CHART_AMBER,
        annotation_text="Bayrak Eşiği (0.0)",
        annotation_position="top right",
    )
    fig_anom.update_layout(
        xaxis_title="Anomali Skoru (-decision_function)",
        yaxis_title="Kayıt Sayısı",
        margin=dict(t=45, b=20, l=20, r=20),
        height=350,
    )
    st.plotly_chart(fig_anom, width="stretch")

    f1, f2 = st.columns([1.0, 2.0])
    with f1:
        only_flagged = st.checkbox(
            "Sadece bayraklı kayıtları göster (`anomaly_flag = True`)",
            value=True,
            key="tab3_only_flagged",
        )
    with f2:
        available_grades = sorted(df[GRADE_COLUMN].astype(str).unique().tolist())
        selected_grades = st.multiselect(
            "Çelik kalitesi filtresi (`Sac kalite`)",
            options=available_grades,
            default=[],
            placeholder="Tüm kaliteler",
            key="tab3_grade_filter",
        )

    filtered = df.copy()
    if only_flagged:
        filtered = filtered[filtered["anomaly_flag"]]
    if selected_grades:
        filtered = filtered[filtered[GRADE_COLUMN].isin(selected_grades)]
    filtered = filtered.sort_values("anomaly_score", ascending=False)

    st.markdown(f"**Gösterilen kayıt sayısı:** `{len(filtered)}`")
    preferred_cols = [
        GROUP_COLUMN,
        "Stok no",
        GRADE_COLUMN,
        "anomaly_flag",
        "anomaly_score",
        CEQ_COLUMN,
        "C",
        "Mn",
        "Sç.Def",
        "Tav Fırını",
        "Fırın Sıc.",
        "Fırın Hız",
        "Soğuk Çek. Mak.",
        TARGET_TENSILE,
        TARGET_YIELD,
    ]
    display_cols = [c for c in preferred_cols if c in filtered.columns]
    st.dataframe(filtered[display_cols], width="stretch", hide_index=True)


def _initialize_simulator_defaults(
    df_excel: pd.DataFrame,
    selected_grade: str,
) -> None:
    """Populate simulator numeric inputs with median values of the selected steel grade."""
    sub = df_excel[df_excel[GRADE_COLUMN] == selected_grade]
    source = sub if len(sub) > 0 else df_excel
    for col in RAW_NUMERIC_FEATURES:
        st.session_state[f"sim_{col}"] = float(source[col].median())
    for cat_col in ("Tav Fırını", "Soğuk Çek. Mak."):
        mode_vals = source[cat_col].dropna().mode()
        if len(mode_vals) > 0:
            st.session_state[f"sim_{cat_col}"] = str(mode_vals.iloc[0])


def render_tab_simulator(
    df_excel: pd.DataFrame,
    observed_ranges: dict[str, tuple[float, float, float]],
    grade_errors_df: pd.DataFrame,
    tensile_model: Any,
    yield_model: Any,
) -> None:
    """Tab 4: Single-record interactive Tensile & Yield prediction simulator."""
    st.subheader("Tekil Tahmin Simülatörü (`XGBoost`)")
    st.caption(
        "Kayıtlı `xgb_tensile.joblib` ve `xgb_yield.joblib` modelleri kullanılarak anlık tahmin üretilir. "
        "`Ceq` değeri doğrudan `src.steelpipe.features.compute_iiw_ceq` ile hesaplanır."
    )

    grades_sorted = df_excel[GRADE_COLUMN].value_counts().index.tolist()
    furnaces_sorted = sorted(df_excel["Tav Fırını"].dropna().astype(str).unique().tolist())
    machines_sorted = sorted(
        df_excel["Soğuk Çek. Mak."].dropna().astype(str).unique().tolist()
    )

    # Initialize defaults once on first visit
    if "sim_initialized" not in st.session_state:
        st.session_state["sim_grade"] = grades_sorted[0]
        _initialize_simulator_defaults(df_excel, grades_sorted[0])
        st.session_state["sim_initialized"] = True

    top_c1, top_c2, top_c3, top_btn = st.columns([1.2, 1.4, 1.6, 1.1])
    with top_c1:
        selected_grade = st.selectbox(
            "Sac kalite",
            options=grades_sorted,
            key="sim_grade",
        )
    with top_btn:
        st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
        if st.button("Kalite medyanlarını yükle", width="stretch"):
            _initialize_simulator_defaults(df_excel, selected_grade)
            st.rerun()

    with top_c2:
        selected_furnace = st.selectbox(
            "Tav Fırını",
            options=furnaces_sorted,
            key="sim_Tav Fırını",
        )
    with top_c3:
        selected_machine = st.selectbox(
            "Soğuk Çek. Mak.",
            options=machines_sorted,
            key="sim_Soğuk Çek. Mak.",
        )

    st.markdown("#### Kimyasal Bileşim Girdileri")
    chem_cols = st.columns(4)
    chem_values: dict[str, float] = {}
    for idx, elem in enumerate(CHEMICAL_COLUMNS):
        obs_min, _, obs_max = observed_ranges[elem]
        with chem_cols[idx % 4]:
            chem_values[elem] = st.number_input(
                label=f"{elem} (gözlenen: {obs_min:.3f}–{obs_max:.3f})",
                min_value=0.0,
                max_value=20.0,
                step=0.005 if elem in ("Mo", "V", "Ni", "Cu") else 0.01,
                format="%.4f",
                key=f"sim_{elem}",
            )

    st.markdown("#### Proses Parametreleri")
    proc_cols = st.columns(3)
    proc_values: dict[str, float] = {}
    proc_steps = {"Sç.Def": 0.01, "Fırın Sıc.": 1.0, "Fırın Hız": 1.0}
    proc_formats = {"Sç.Def": "%.3f", "Fırın Sıc.": "%.1f", "Fırın Hız": "%.1f"}
    for idx, pcol in enumerate(PROCESS_NUMERIC_COLUMNS):
        obs_min, _, obs_max = observed_ranges[pcol]
        with proc_cols[idx]:
            proc_values[pcol] = st.number_input(
                label=f"{pcol} (gözlenen: {obs_min:.2f}–{obs_max:.2f})",
                min_value=0.0,
                max_value=2000.0,
                step=proc_steps[pcol],
                format=proc_formats[pcol],
                key=f"sim_{pcol}",
            )

    # Assemble single-row DataFrame and compute IIW Ceq via src.steelpipe.features
    input_payload: dict[str, Any] = {
        GRADE_COLUMN: selected_grade,
        "Tav Fırını": selected_furnace,
        "Soğuk Çek. Mak.": selected_machine,
        **chem_values,
        **proc_values,
    }
    input_df = pd.DataFrame([input_payload])
    ceq_series = compute_iiw_ceq(input_df)
    ceq_value = float(ceq_series.iloc[0])
    input_df[CEQ_COLUMN] = ceq_value

    # Predict with pre-trained pipelines (no training performed)
    pred_tensile = float(tensile_model.predict(input_df)[0])
    pred_yield = float(yield_model.predict(input_df)[0])
    yield_ratio = pred_yield / pred_tensile if pred_tensile > 0 else 0.0

    st.markdown("---")
    st.markdown("#### Tahmin Sonuçları")
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Tahmini Çekme Dayanımı", f"{pred_tensile:.1f} MPa", border=True)
    r2.metric("Tahmini Akma Dayanımı", f"{pred_yield:.1f} MPa", border=True)
    r3.metric("Otomatik IIW Ceq", f"{ceq_value:.4f}", border=True)
    r4.metric("Akma / Çekme Oranı", f"{yield_ratio:.3f}", border=True)

    if pred_yield >= pred_tensile:
        st.error(
            f"Fiziksel tutarlılık uyarısı: Tahmini Akma ({pred_yield:.1f} MPa) ≥ "
            f"Tahmini Çekme ({pred_tensile:.1f} MPa). Girdiler veri dağılımı dışında olabilir."
        )

    # Out-of-range check against observed training min-max ranges
    oor_items = check_out_of_range_values(input_df, observed_ranges)
    if oor_items:
        st.warning(
            f"**Out-of-range (dağılım dışı) uyarısı:** `{len(oor_items)}` özellik "
            "eğitim verisindeki gözlenen min–maks aralığının dışında. Ağaç tabanlı modeller "
            "dağılım dışında güvenilir ekstrapolasyon yapamaz; ayrıca gözlenen aralıklar firma "
            "onaylı işletme limiti değildir.",
            icon="🚨",
        )
        st.dataframe(pd.DataFrame(oor_items), width="stretch", hide_index=True)
    else:
        st.success(
            "Girilen tüm sayısal değerler ve hesaplanan Ceq, 833 kayıtlık gözlenen veri "
            "aralığı içerisindedir (not: gözlenen aralıklar firma onaylı işletme limiti değildir)."
        )

    # Historical GroupKFold MAE lookup for selected steel grade
    grade_row = grade_errors_df[grade_errors_df[GRADE_COLUMN] == str(selected_grade)]
    if not grade_row.empty:
        row = grade_row.iloc[0]
        st.info(
            f"**Seçilen Kalite (`{selected_grade}`, n={int(row['n'])}) Geçmiş GroupKFold OOF Hatası (`XGBoost`):**  \n"
            f"- **Çekme MAE:** `{float(row['tensile_mae']):.2f} MPa` (RMSE: `{float(row['tensile_rmse']):.2f} MPa`)  \n"
            f"- **Akma MAE:** `{float(row['yield_mae']):.2f} MPa` (RMSE: `{float(row['yield_rmse']):.2f} MPa`)",
            icon="📊",
        )
    else:
        n_grade = int((df_excel[GRADE_COLUMN] == str(selected_grade)).sum())
        st.info(
            f"`{selected_grade}` düşük frekanslı bir kalitedir (veri setinde n={n_grade}); "
            "en sık 6 kalite hata tablosunda (`grade_errors.csv`) yer almamaktadır. "
            "Düşük örnekli kalitelerde tahmin belirsizliği daha yüksek olabilir.",
            icon="ℹ️",
        )


def main() -> None:
    """Render the SteelPipe Capstone Streamlit MVP application."""
    st.set_page_config(
        page_title="SteelPipe — Mekanik Özellik Karar Destek MVP",
        page_icon="🏭",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_corporate_styles()

    st.markdown(
        """
        <div class="steel-header">
            <h1>SteelPipe Capstone — Mekanik Özellik Tahmin & Doğrulama Paneli</h1>
            <p>Soğuk çekim çelik boru üretiminde Çekme &amp; Akma dayanımı karar destek MVP'si (Phase 1.2)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div class="disclaimer-banner"><strong>Mühendislik Sorumluluk Uyarısı:</strong> {DISCLAIMER_TEXT}</div>',
        unsafe_allow_html=True,
    )

    missing_files = check_missing_artifacts()
    if missing_files:
        st.error(
            "Gerekli kayıtlı çıktılar eksik: "
            + ", ".join(f"`{name}`" for name in missing_files)
            + ". Lütfen önce `.venv` içinde `python -m src.steelpipe.cli run-all` komutunu çalıştırın."
        )
        return

    schema_report = load_json_artifact(str(REQUIRED_ARTIFACTS["schema_report.json"]))
    split_manifest = load_json_artifact(str(REQUIRED_ARTIFACTS["split_manifest.json"]))
    cv_df = load_csv_artifact(str(REQUIRED_ARTIFACTS["cv_comparison.csv"]))
    grade_errors_df = load_csv_artifact(str(REQUIRED_ARTIFACTS["grade_errors.csv"]))
    anomalies_df = load_csv_artifact(str(REQUIRED_ARTIFACTS["anomalies.csv"]))
    df_excel, observed_ranges = load_readonly_excel_summary()
    tensile_model, yield_model = load_saved_models()

    render_sidebar(schema_report=schema_report, split_manifest=split_manifest)

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Veri & Şema Özeti",
            "2. Doğrulama & Model Kıyası",
            "3. Anomali İnceleme",
            "4. Tekil Tahmin Simülatörü",
        ]
    )

    with tab1:
        render_tab_data_summary(schema_report=schema_report, df_excel=df_excel)
    with tab2:
        render_tab_validation(
            cv_df=cv_df,
            grade_errors_df=grade_errors_df,
            split_manifest=split_manifest,
        )
    with tab3:
        render_tab_anomalies(anomalies_df=anomalies_df)
    with tab4:
        render_tab_simulator(
            df_excel=df_excel,
            observed_ranges=observed_ranges,
            grade_errors_df=grade_errors_df,
            tensile_model=tensile_model,
            yield_model=yield_model,
        )


if __name__ == "__main__":
    main()
