# Durum

**Güncelleme:** 2026-12-16
**Faz:** Phase 1–7'nin zorunlu işleri bitti. Final modeller **kullanıcı onayı bekliyor**; uygulama "Geçici model" gösteriyor.

## Bugünkü sonuç (deney 0005, seçim yordamının tamamı, yeni siparişe genelleme)
| Hedef | MAE | RMSE | R² | Sunum hedefi (R² ≥ 0.85, RMSE ≤ 30) |
|---|---|---|---|---|
| Çekme | 14.3 [12.6, 16.4] | 19.7 | 0.91 | Tutuyor |
| Akma | 26.6 [23.1, 30.5] | 36.9 | 0.71 | Tutmuyor |

Uygulamadaki geçici modeller: Çekme ayarlanmış XGBoost, Akma Ridge.
**Final önerisi:** iki hedefte de ayarlanmamış XGBoost (karar 0009). Olağan testte eşdeğer (14.0 / 26.3), yeni kimyada daha
sağlam. Akma'da Ridge seçimi rastgele tohuma bağlı çıktı (deney 0009).
**Zayıf nokta:** hiç görülmemiş dökümde %90 aralık tutmuyor (Çekme'de %66–77).

## Sıradaki iş
1. Final modeller için onay; onaydan sonraki adımlar karar 0009 içinde.
2. Rapor için doğrulanmış tablo ve şekiller (metni öğrenciler yazar).
3. Demo provası: `docs/demo-senaryosu.md`, internet kapalıyken ve ikinci bilgisayarda.
4. Firmaya sorular: `docs/open_questions.md` (çift çekim, ölçü, teslim durumu öncelikli).

## Bilinmesi gerekenler
- Deney çıktıları ve model `artifacts/` altında, git dışında. Yeni makinede: `docs/kullanim-kilavuzu.md`.
- Ekran görüntüsü ve deneme için demo modeli kullan (`start.ps1 -Demo`); firma ayarlarını gösterme.
- Akma R² tavanı mevcut girdilerle yaklaşık 0.87 (tahmin).

## Takvim
Özellik dondurma 3 Ocak, rapor ve video 10 Ocak, jüri 13 Ocak, demo 14 Ocak 2027.
