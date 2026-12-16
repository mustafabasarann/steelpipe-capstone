# Gereksinimler ve teslimler

| Teslim | Tarih |
|---|---|
| Rapor (Teams şablonu) ve video (en çok 4 dk, en az 720p) | 10 Ocak 2027 23:59 |
| Final jürisi (yaklaşık 8 dk) | 13 Ocak 2027 09:30–12:30 |
| Demo (katılım zorunlu) | 14 Ocak 2027 13:30–17:30 |

Geç rapor günde −5 (en çok 10), geç video −5. Notlama: öneri %10, ara %30, final %60.

## Resmî kapsam (konu 3, VERIFIED)
Uçtan uca ML hattı; soğuk çekme ve ısıl işlem girdileri; ön işleme, aykırı değer, özellik mühendisliği;
XGBoost, LightGBM, Random Forest **ve MLP** için karşılaştırmalı hiperparametre optimizasyonu; değişen üretim
parametreleri için karar destek modeli; **NLP bileşeni**.

## İlk sunumdaki başarı ölçütleri (değiştirilmez, sonucu olduğu gibi raporlanır)
1. Çekme ve Akma için R² ≥ 0.85 ve RMSE ≤ 30 MPa.
2. Arayüz yanıtı ≤ 5 sn.
3. Tanımlı fiziksel tutarsızlıkların (YS ≥ UTS gibi) tamamı yakalanır.
4. Çapraz doğrulama yapılır, ana kaliteler ayrı incelenir.

## Danışman ve firma beklentileri
Tekrarlı değerlendirme, kalite bazlı hata, ters arama, SHAP, A4 rapor, küçük yerel LLM. İsteğe bağlı: CNN-LSTM, kümeleme.

## Bileşen sınıfları
- **Zorunlu:** veri doğrulama, Çekme/Akma tahmini, 7 model karşılaştırması (dummy, kalite ortalaması, Ridge, RF, XGB, LGBM,
  MLP), gruplu değerlendirme, anomali uyarısı, SHAP, tahmin aralığı, ters arama, Streamlit, hafif NLP yorumu, A4 PDF.
- **İsteğe bağlı:** CNN-LSTM, kümeleme, Ollama katmanı (şablon zorunlu kısmı karşılar).
- **Firmaya bağlı:** geometri, çift çekim bayrağı, maliyet/hız önerisi, müşteri toleransı, onaylı sınırlar, eski veri.
