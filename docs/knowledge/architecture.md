# Mimari

Tek Python paketi, tek Streamlit uygulaması, dosya tabanlı kayıt. Veritabanı, API sunucusu ve RAG yok.

| Modül | Sorumluluk | Faz |
|---|---|---|
| `data/` contract, loader, quality, groups | Excel'i hash ile doğrula, bayrakla, grupla | 2 |
| `evaluation/` splits, metrics, noise | Bölünmeler, metrikler, gürültü tabanı | 2–3 |
| `features/build` | Ceq seçenekleri, kalite aç/kapa | 3 |
| `evaluation/` experiment, tuning, sensitivity | Kayıtlı deney, iç içe ayarlama, zamana göre ayırma | 3–4 |
| `models/` registry, intervals, bundle | Modeller, %90 aralık, model paketi | 3–4 |
| `explain/shap_report` | SHAP katkıları; kimya tek toplam | 4 |
| `anomaly/reference` | Kaliteye göre aralık, oran, yakınlık, Isolation Forest | 5 |
| `recipe/search` | Yalnız birlikte kaydedilmiş ayarların sıralanması | 6 |
| `narrative/`, `report/a4` | Türkçe yorum, PDF | 7 |
| `data/intake` | Yabancı tabloyu oku, sütun ve birim tanı, firma kayıtlarıyla karşılaştır | Ek |
| `narrative/` column_mapper, dataset_report | Yerel modelden sütun önerisi, karşılaştırma özeti | Ek |
| `external` | Yayımlanmış veriden kurulan bilgi; yalnız deney 0015 kullanır, uygulama kullanmaz | Ek |
| `service.py` | Arayüzün tek giriş noktası | 3'ten itibaren |

Akış: Excel → sözleşme → bayraklar → özellikler → gruplu değerlendirme → model paketi → servis → arayüz ve rapor.

- Fizik ve dosya hataları `data/quality`, geçmişe göre uyarılar `anomaly/reference` içindedir.
- `scripts/`: kurulum, başlatma, yapay demo modeli ve tek seferlik deneyler (0006–0008).
- Planda olup yapılmayanlar (isteğe bağlı): kümeleme, CNN-LSTM.
- Veri kopyalanmaz. Yol `configs/data.local.toml` içinde (git dışı), dosya SHA-256 ile doğrulanır.
- Model paketi: pipeline, girdi şeması, veri hash'i, ayarlar, sürümler, metrikler, aralık kalibrasyonu. Uyuşmazsa yüklenmez.
