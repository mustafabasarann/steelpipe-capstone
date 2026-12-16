# Durum

**Güncelleme:** 2026-12-16
**Faz:** Phase 1–7 bitti, final modeller uygulamada. Phase 8: rapor, prova ve teslim.

## Final sonuç (deney 0012, yeni siparişe genelleme)
| Hedef | Model | MAE | RMSE | R² | Sunum hedefi (R² ≥ 0.85, RMSE ≤ 30) |
|---|---|---|---|---|---|
| Çekme | XGBoost | 14.0 [12.3, 16.0] | 19.4 | 0.91 | Tutuyor |
| Akma | Ridge + XGBoost ortalaması | 25.5 [22.3, 29.3] | 35.5 | 0.73 | **Tutmuyor** |

Seçim, önceden yazılmış kuralla ve üç genelleme testiyle yapıldı (deney 0011, karar 0009).
**Sınırlar:** bağımsız son test kümesi yok. %90 aralık hiç görülmemiş dökümde %74 (Çekme) ve %83 (Akma) kapsıyor.

## Dış veri ve yerel LLM (2026-12-16, dal `gokhan/dis-veri-ve-llm`)
Uygun hazır dış veri seti bulunamadı. On kullanım yolu denendi, hiçbiri final modelleri güvenilir biçimde geçmedi (deney 0015);
**final modeller değişmiyor**. Uygulamaya "Yeni veri seti" ekranı eklendi (deney 0014). Dal henüz `main`'e alınmadı.

## Sıradaki iş
1. Rapor metni, sunum ve video (öğrenciler). Tablo ve şekiller: `docs/rapor/`.
2. Demo provası: `docs/demo-senaryosu.md`, internet kapalıyken ve ikinci bilgisayarda.
3. Firmaya sorular: `docs/open_questions.md` (çift çekim, ölçü, teslim durumu öncelikli). Yeni sipariş verisi gelirse
   modeller değiştirilmeden bir kez ölçülmeli; bu ilk gerçek bağımsız test olur.
4. Akma için en umut verici yol: çift çekim ve ölçü bilgisi, sonra eski 2.405 satırlık dosya (firma onayı gerekir, karar 0005).

## Bilinmesi gerekenler
- Deney çıktıları ve model `artifacts/` altında, git dışında. Yeni makinede: `docs/kullanim-kilavuzu.md`.
- Ekran görüntüsü ve deneme için demo modeli kullan (`start.ps1 -Demo`); firma ayarlarını gösterme.
- Akma R² tavanı mevcut girdilerle yaklaşık 0.87 (tahmin).

## Takvim
Özellik dondurma 3 Ocak, rapor ve video 10 Ocak, jüri 13 Ocak, demo 14 Ocak 2027.
