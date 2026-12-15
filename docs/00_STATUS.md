# Durum

**Güncelleme:** 2026-12-15
**Faz:** Phase 1, 2 ve 3 tamamlandı. Tek sayfalık tahmin ekranı geçici modelle çalışıyor.

## Bugünkü sonuç (deney 0002, yeni siparişe genelleme)
| Hedef | En iyi | MAE | RMSE | R² | Sunum hedefi |
|---|---|---|---|---|---|
| Çekme | XGBoost | 14.0 | 19.4 | 0.91 | Tutuyor |
| Akma | Ridge | 26.3 | 36.1 | 0.72 | Tutmuyor |

Akma'da hiçbir model kalite ortalamasını sağlam biçimde geçmiyor (fark yaklaşık 1.8 MPa).

## Sıradaki iş: Phase 4, model geliştirme
1. Beklentileri deney kaydına önceden yaz.
2. Ceq (yok / IIW / firma) ve kalite adı (var / yok) karşılaştırması.
3. MLP ve iç içe Optuna ayarı (iç katlar `grouped_folds` ile; dış kat ayarlamaya girmez).
4. Gruplu conformal aralık; kapsama kalite bazında ölçülür. SHAP tekrarlar üzerinden.
5. Duyarlılık: aynı kimyalı kayıtlar çıkarılınca hata; zamana göre ayrılmış ikincil test.
6. İki denetçi, ardından final model için **kullanıcı onayı**.

## Bekleyen kullanıcı kararı
Seçim kuralındaki bootstrap sayısı (`docs/open_questions.md` 14).

## Bilinmesi gerekenler
- Deney çıktıları ve model `artifacts/` altında, git dışında. Yeni makinede: `data.local.toml` oluştur, iki deneyi çalıştır, `train`.
- Akma R² tavanı mevcut girdilerle yaklaşık 0.87 (tahmin).

## Takvim
Özellik dondurma 3 Ocak, rapor ve video 10 Ocak, jüri 13 Ocak, demo 14 Ocak 2027.
