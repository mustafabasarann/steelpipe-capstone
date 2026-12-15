# Durum

**Güncelleme:** 2026-12-15
**Faz:** Phase 1–7'nin zorunlu işleri bitti. Final modeller **kullanıcı onayı bekliyor**; uygulama "Geçici model" gösteriyor.

## Bugünkü sonuç (deney 0005, seçim yordamının tamamı, yeni siparişe genelleme)
| Hedef | MAE | RMSE | R² | Sunum hedefi (R² ≥ 0.85, RMSE ≤ 30) |
|---|---|---|---|---|
| Çekme | 14.3 [12.6, 16.4] | 19.7 | 0.91 | Tutuyor |
| Akma | 26.6 [23.1, 30.5] | 36.9 | 0.71 | Tutmuyor |

**Final adayları** (yalnız iç katlarla, karar 0008): Çekme XGBoost, Akma Ridge.
**Akma için uyarı:** beş ayarlı ailenin iç hatası neredeyse eşit; en yeni siparişlerde Ridge en kötüsüydü (23.2, ağaç modelleri
18.6–18.8). Sonuç görüldükten sonra seçim değiştirilmedi (deney 0006). Raporda yazılmalı.

## Sıradaki iş
1. Final modeller için onay. Onaydan sonra `configs/model.toml` içinde `status = "final"` ve yeniden `train`.
2. Rapor için doğrulanmış tablo ve şekiller (metni öğrenciler yazar).
3. Demo senaryosu ve yedeği; internet kapalıyken deneme.
4. Firmaya sorular: `docs/open_questions.md` (çift çekim, ölçü, teslim durumu öncelikli).

## Bilinmesi gerekenler
- Deney çıktıları ve model `artifacts/` altında, git dışında. Yeni makinede: `docs/kullanim-kilavuzu.md`.
- Ekran görüntüsü ve deneme için demo modeli kullan (`start.ps1 -Demo`); firma ayarlarını gösterme.
- Akma R² tavanı mevcut girdilerle yaklaşık 0.87 (tahmin).

## Takvim
Özellik dondurma 3 Ocak, rapor ve video 10 Ocak, jüri 13 Ocak, demo 14 Ocak 2027.
