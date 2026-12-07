# SteelPipe Capstone — Çelik Boru Mekanik Özellik Tahmini (Phase 1.2 + Streamlit MVP)

Soğuk çekim çelik boru üretiminde kimyasal bileşim ve proses parametrelerinden üretim sonrası **Çekme (`Çekme (Mpa)`)** ve **Akma (`Akma (Mpa)`)** dayanımlarını tahmin eden, veri sızıntısına karşı korumalı, tekrar üretilebilir makine öğrenmesi altyapısı ve erken aşama karar destek arayüzü.

> **Mühendislik Sorumluluk Uyarısı:**  
> Erken aşama mühendislik karar desteği içindir; fiziksel çekme/akma testlerinin yerine geçmez. Gözlenen fırın aralıkları firma onaylı işletme limiti değildir.

> **Gizlilik Notu (PRIVATE Repo):**  
> Ham firma verisi (`data/raw/1505 Raporu.xlsx`) iki ekip üyesinin birebir aynı veri üzerinde çalışabilmesi için bu **PRIVATE** GitHub deposunda takip edilmektedir. Dosya **kesinlikle salt-okunurdur** ve bu depo **asla public yapılmamalıdır**.

---

## Mevcut Durum (Phase 1.2 + Streamlit MVP)

- **Veri Seti:** 833 gerçek firma kaydı, 19 ham sütun, 142 benzersiz `Sipariş`, 25 `Sac kalite` (`data/raw/1505 Raporu.xlsx` repoda hazır bulunur, ayrıca kopyalamanıza gerek yoktur).
- **Özellik Mühendisliği:** IIW Karbon Eşdeğeri (`Ceq = C + Mn/6 + (Cr + Mo + V)/5 + (Ni + Cu)/15`) satır bazında ve veri sızıntısız hesaplanır (`12 sayısal + 3 kategorik = 15` model girdisi; `%60.98` eksik `Doğrultma Mak.` ve kimlik sütunları açıkça hariç tutulur).
- **Doğrulama Protokolleri:** Aynı 833 kayıt üzerinde **5-Fold Random `KFold`** ve **`Sipariş` tabanlı 5-Fold `GroupKFold`** (`zero_group_overlap = True`) kıyaslanır; tüm ön işleme adımları yalnızca eğitim katlamalarına fit edilir.
- **Modeller:** `Çekme (Mpa)` ve `Akma (Mpa)` için ayrı ayrı `DummyRegressor`, `Ridge`, `RandomForestRegressor`, `XGBRegressor` ve `LGBMRegressor` (`random_state = 42`).
- **Anomali Tespiti:** `IsolationForest` ile şüpheli kayıtlar yalnızca bayraklanır ve skorlanır (`42 / 833`); **hiçbir kayıt otomatik silinmez**.
- **Streamlit MVP (`app/streamlit_app.py`):** Yeniden model eğitimi yapmaz; yalnızca `artifacts/metrics/` ve `artifacts/models/` altındaki kayıtlı çıktıları okur.

---

## Hızlı Kurulum (Windows PowerShell)

`data/raw/1505 Raporu.xlsx` dosyası Private repoda zaten bulunduğu için ek veri kopyalama adımı gerekmez. Aşağıdaki komutları sırayla çalıştırın:

```powershell
# 1. Private repoyu klonlayın ve klasöre girin
git clone <PRIVATE_REPO_URL>
cd steel_pipe_proje

# 2. Sanal ortamı oluşturun ve etkinleştirin
python -m venv .venv
.\.venv\Scripts\activate

# 3. Bağımlılıkları kurun
pip install -r requirements.txt

# 4. Değerlendirme, anomali taraması ve final modelleri üretin (artifacts/ çıktıları)
python -m src.steelpipe.cli run-all

# 5. Test paketini doğrulayın
python -m pytest -v

# 6. Streamlit karar destek arayüzünü başlatın
streamlit run app/streamlit_app.py
```

---

## Akma dayanımı deneyleri

`run-all` komutu, `artifacts/metrics/yield_oof_diagnostics.csv` içinde sipariş bazlı GroupKFold hata dökümünü de üretir. `fold` alanı boş olan satırlar, tüm doğrulama katlarının birleştirilmiş OOF tahminlerini özetler. Negatif `bias_mpa` düşük tahmin eğilimini gösterir. `order_weighted_mae_mpa`, önce her siparişin MAE değerini hesaplar, sonra bunlara eşit ağırlık verir. `p90_abs_error_mpa` mutlak hatanın 90. yüzdeliğidir. Kayıt sayısı sıfır olan kalite ve kat çiftlerinde hata alanları boştur.

İki proses etkileşimini ayrı ayrı ve düzenlileştirilmiş XGBoost adaylarını değerlendirmek için mevcut sanal ortamdan çalıştırın.

```powershell
.\.venv\Scripts\python.exe -m src.steelpipe.yield_experiments
```

Deney komutu `yield_experiment_comparison.csv`, `yield_experiment_diagnostics.csv` ve `yield_experiment_settings.json` dosyalarını `artifacts/metrics/` altında üretir. Model ayarları yalnızca dış katın eğitim verisi içinde sipariş bazlı doğrulamayla seçilir. Yeni üretim lotlarına genelleme için `Sipariş` ve `Stok no` alanlarının lot ve tekrarlı ölçümlerle ilişkisinin firma tarafından doğrulanması gerekir.

---

## Proje Yapısı

```text
steel_pipe_proje/
├── AGENTS.md                  # Antigravity & Codex ortak proje anayasası ve sözleşmeler
├── README.md                  # Kurulum, çalıştırma ve ekip çalışma rehberi
├── .gitattributes             # CRLF/LF satır sonu koruması ve binary dosya kuralları
├── .gitignore                 # .venv/, önbellek ve üretilen artifacts/* hariç tutma
├── requirements.txt           # Python bağımlılıkları
├── data/
│   └── raw/
│       └── 1505 Raporu.xlsx   # Salt-okunur firma verisi (Private repoda takip edilir)
├── src/
│   └── steelpipe/
│       ├── __init__.py
│       ├── config.py          # Göreceli yollar, şema sabitleri, IIW Ceq tanımı
│       ├── data_loader.py     # Salt-okunur Excel okuma & şema doğrulama
│       ├── features.py        # Veri sızıntısız IIW Ceq hesaplama
│       ├── preprocessing.py   # Eğitim katlamasına fit edilen ColumnTransformer
│       ├── models.py          # Model tanımları ve joblib kaydetme/yükleme
│       ├── evaluation.py      # Random KFold vs Sipariş GroupKFold & grade MAE
│       ├── yield_experiments.py # Akma özellik ve model deneyleri
│       ├── anomaly.py         # Silmesiz Isolation Forest bayraklama
│       └── cli.py             # `python -m src.steelpipe.cli run-all`
├── app/
│   └── streamlit_app.py       # 4 sekmeli salt-okunur Streamlit MVP arayüzü
├── tests/
│   └── test_pipeline.py       # Şema, Ceq, sızıntısızlık, anomali ve model testleri
└── artifacts/                 # Üretilen metrik ve model çıktıları (.gitkeep hariç git dışı)
    ├── metrics/.gitkeep
    └── models/.gitkeep
```

---

## Ekip Paralel Çalışma & Branch Akışı

Tüm kurallar, kırılmaması gereken sözleşmeler ve tamamlanma kapısı kök dizindeki **[AGENTS.md](AGENTS.md)** dosyasında tanımlıdır. Hem **Google Antigravity** (Mustafa) hem **OpenAI Codex** (Gökhan) aynı `AGENTS.md` anayasasına uyar.

| Ekip Üyesi | Araç | Branch Öneki | Birincil Modül Sahipliği |
| :--- | :--- | :--- | :--- |
| **Mustafa** | Google Antigravity | `mustafa/*` | `src/steelpipe/data_loader.py`, `src/steelpipe/anomaly.py`, `app/streamlit_app.py` |
| **Gökhan** | OpenAI Codex | `gokhan/*` | `src/steelpipe/features.py`, `src/steelpipe/models.py`, `src/steelpipe/evaluation.py` |

- **Ortak dosyalar** (`config.py`, `preprocessing.py`, `cli.py`, `requirements.txt`, `AGENTS.md`, `tests/`) yalnızca ekip bilgilendirmesi ve PR incelemesiyle değiştirilir.
- **`main` dalına doğrudan commit/push yasaktır.** Her görev kendi dalında geliştirilir ve Pull Request ile birleştirilir:

```powershell
# Yeni görev dalı açma örnekleri
git checkout -b mustafa/streamlit-enhancements
# veya
git checkout -b gokhan/yield-feature-experiments
```

- **Definition of Done (PR öncesi zorunlu kapı):** Her PR öncesinde `.venv` içinde aşağıdaki iki komut çalıştırılıp tamamının geçtiği doğrulanmalıdır:
  ```powershell
  python -m src.steelpipe.cli run-all
  python -m pytest -v
  ```

- **Yerel geri dönüş** için çalışma ağacı temizken aşağıdaki komutlarla `main` dalına geçin ve o dalın çıktılarını üretin. Açık Streamlit oturumunu daha sonra yeniden çalıştırın.

  ```powershell
  git switch main
  .\.venv\Scripts\python.exe -m src.steelpipe.cli run-all
  ```
