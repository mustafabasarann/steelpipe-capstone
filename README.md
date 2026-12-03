# SteelPipe Capstone — Çelik Boru Mekanik Özellik Tahmini (Phase 1.2 + Streamlit MVP)

Soğuk çekim çelik boru üretiminde kimyasal bileşim ve proses parametrelerinden üretim sonrası **Çekme (`Çekme (Mpa)`)** ve **Akma (`Akma (Mpa)`)** dayanımlarını tahmin eden, veri sızıntısına karşı korumalı, tekrar üretilebilir makine öğrenmesi altyapısı ve erken aşama karar destek arayüzü.

> **Mühendislik Sorumluluk Uyarısı:**  
> Erken aşama mühendislik karar desteği içindir; fiziksel çekme/akma testlerinin yerine geçmez. Gözlenen fırın aralıkları firma onaylı işletme limiti değildir.

---

## Mevcut Durum (Phase 1.2 + Streamlit MVP)

- **Veri Seti:** 833 gerçek firma kaydı, 19 ham sütun, 142 benzersiz `Sipariş`, 25 `Sac kalite` (`data/raw/1505 Raporu.xlsx` — **salt-okunur**, repo dışıdır).
- **Özellik Mühendisliği:** IIW Karbon Eşdeğeri (`Ceq = C + Mn/6 + (Cr + Mo + V)/5 + (Ni + Cu)/15`) satır bazında ve veri sızıntısız hesaplanır (`12 sayısal + 3 kategorik = 15` model girdisi; `%60.98` eksik `Doğrultma Mak.` ve kimlik sütunları açıkça hariç tutulur).
- **Doğrulama Protokolleri:** Aynı 833 kayıt üzerinde **5-Fold Random `KFold`** ve **`Sipariş` tabanlı 5-Fold `GroupKFold`** (`zero_group_overlap = True`) kıyaslanır; tüm ön işleme adımları yalnızca eğitim katlamalarına fit edilir.
- **Modeller:** `Çekme (Mpa)` ve `Akma (Mpa)` için ayrı ayrı `DummyRegressor`, `Ridge`, `RandomForestRegressor`, `XGBRegressor` ve `LGBMRegressor` (`random_state = 42`).
- **Anomali Tespiti:** `IsolationForest` ile şüpheli kayıtlar yalnızca bayraklanır ve skorlanır (`42 / 833`); **hiçbir kayıt otomatik silinmez**.
- **Streamlit MVP (`app/streamlit_app.py`):** Yeniden model eğitimi yapmaz; yalnızca `artifacts/metrics/` ve `artifacts/models/` altındaki kayıtlı çıktıları okur.

### Doğrulanmış Kapsam Sınırları
- Dış veri birleştirme (ör. Mendeley) ve CNN/LSTM bu fazda **kapsam dışıdır**.
- Doğrulanmamış fırın işletme limitleri, kabul toleransları veya enerji/maliyet hesapları **uydurulmaz**.

---

## Kurulum Adımları

### 1. Sanal Ortam (`.venv`) Hazırlama
Proje kök dizininde (Windows PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Ham Firma Verisini Yerleştirme (Salt-Okunur)
Firma Excel raporunu şu göreceli yola yerleştirin:

```text
data/raw/1505 Raporu.xlsx
```

> **Önemli:** `data/**/*.xlsx` dosyaları `.gitignore` ile hariç tutulmuştur. Ham Excel dosyalarını **asla değiştirmeyin** ve **asla commit etmeyin**.

---

## Temel Komutlar

Tüm komutları `.venv` ortamından çalıştırın:

### 1. Değerlendirme, Anomali Taraması ve Final Modellerin Üretimi
```powershell
.\.venv\Scripts\python.exe -m src.steelpipe.cli run-all
```
Bu komut `artifacts/metrics/` (`schema_report.json`, `cv_comparison.csv`, `cv_comparison.json`, `grade_errors.csv`, `split_manifest.json`, `anomalies.csv`) ve `artifacts/models/` (`xgb_tensile.joblib`, `xgb_yield.joblib`) çıktılarını deterministik olarak oluşturur.

### 2. Test Paketini Çalıştırma
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### 3. Streamlit Karar Destek Arayüzünü Başlatma
> Önce `run-all` komutunu en az bir kez çalıştırarak `artifacts/` çıktılarını üretmiş olmanız gerekir.

```powershell
.\.venv\Scripts\streamlit.exe run app/streamlit_app.py
```

---

## Proje Yapısı

```text
steel_pipe_proje/
├── AGENTS.md                  # Proje kısıtları, hedefler ve ekip kuralları
├── README.md                  # Kurulum, kullanım ve ekip çalışma rehberi
├── requirements.txt           # Python bağımlılıkları
├── data/
│   └── raw/
│       └── 1505 Raporu.xlsx   # Salt-okunur firma verisi (git'e eklenmez)
├── src/
│   └── steelpipe/
│       ├── __init__.py
│       ├── config.py          # Göreceli yollar, şema sabitleri, IIW Ceq tanımı
│       ├── data_loader.py     # Salt-okunur Excel okuma & şema doğrulama
│       ├── features.py        # Veri sızıntısız IIW Ceq hesaplama
│       ├── preprocessing.py   # Eğitim katlamasına fit edilen ColumnTransformer
│       ├── models.py          # Model tanımları ve joblib kaydetme/yükleme
│       ├── evaluation.py      # Random KFold vs Sipariş GroupKFold & grade MAE
│       ├── anomaly.py         # Silmesiz Isolation Forest bayraklama
│       └── cli.py             # `python -m src.steelpipe.cli run-all`
├── app/
│   └── streamlit_app.py       # 4 sekmeli salt-okunur Streamlit MVP arayüzü
├── tests/
│   └── test_pipeline.py       # Şema, Ceq, sızıntısızlık, anomali ve model testleri
└── artifacts/                 # Üretilen metrik ve model çıktıları (git'e eklenmez)
    ├── metrics/
    └── models/
```

---

## Ekip Paralel Çalışma Rehberi

Çakışmaları en aza indirmek için modül sahipliği `AGENTS.md` ile belirlenmiştir:

| Ekip Üyesi | Birincil Modül Sahipliği | Odak Alanı |
| :--- | :--- | :--- |
| **Mustafa** | `src/steelpipe/data_loader.py`, `src/steelpipe/anomaly.py`, `app/streamlit_app.py` | Veri hattı, şema doğrulama, silmesiz anomali taraması, Streamlit arayüzü |
| **Gökhan** | `src/steelpipe/features.py`, `src/steelpipe/models.py`, `src/steelpipe/evaluation.py` | Özellik mühendisliği (`Ceq`), model eğitimi/kıyası, GroupKFold ve kalite bazlı hata analizi |

- **Ortak dosyalar** (`config.py`, `preprocessing.py`, `cli.py`, `tests/test_pipeline.py`) üzerinde değişiklik yaparken karşı tarafla önceden haberleşin ve mevcut fonksiyon imzalarını bozmayın.

### Git Branch ve Birleştirme Kuralı
- **`main` / `master` dalına doğrudan commit atmayın.**
- Her yeni görev veya düzeltme için kendi adınızla başlayan kısa ömürlü bir dal açın:
  ```powershell
  git checkout -b feat/mustafa-streamlit-ui
  # veya
  git checkout -b feat/gokhan-yield-error-analysis
  ```
- Pull Request açmadan önce `.venv` içinde `pytest -v` ve gerekiyorsa `python -m src.steelpipe.cli run-all` komutlarının hatasız geçtiğini doğrulayın.
- Ham `.xlsx` dosyalarını, `.venv/` klasörünü ve `artifacts/` çıktılarını asla commit etmeyin (`git status` ile kontrol edin).
