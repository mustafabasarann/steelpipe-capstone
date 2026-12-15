# Hedef mimari (PLANNED; modüller ihtiyaç doğdukça eklenir)

Tek Python paketi, tek Streamlit uygulaması, dosya tabanlı kayıt. Veritabanı, API sunucusu ve RAG yok.

| Modül | Sorumluluk | Faz |
|---|---|---|
| `data/` contract, loader, quality, groups | Excel'i hash ile doğrula, bayrakla, grupla | 2 |
| `evaluation/` splits, metrics, noise | Bölünmeler, metrikler, gürültü tabanı | 2–3 |
| `features/build` | Ceq seçenekleri, kalite aç/kapa | 3 |
| `models/` registry, train, intervals, bundle | Eğitim, aralık, model paketi | 3–4 |
| `explain/` shap_report, clusters | SHAP, isteğe bağlı kümeleme | 4 |
| `anomaly/` rules, novelty | Fizik kuralları, Isolation Forest | 5 |
| `recipe/search` | Kısıtlı ters arama | 6 |
| `narrative/`, `report/a4` | Türkçe yorum, PDF | 7 |
| `service.py` | Arayüzün tek giriş noktası | 3'ten itibaren |

Akış: Excel → sözleşme → bayraklar → özellikler → gruplu değerlendirme → model paketi → servis → arayüz ve rapor.

- Veri kopyalanmaz. Yol `configs/data.local.toml` içinde (git dışı), dosya SHA-256 ile doğrulanır.
- Model paketi: pipeline, girdi şeması, veri hash'i, ayarlar, sürümler, metrikler, aralık kalibrasyonu. Uyuşmazsa yüklenmez.
