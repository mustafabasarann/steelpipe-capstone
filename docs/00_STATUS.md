# Durum

**Güncelleme:** 2026-12-15
**Faz:** Phase 1 (temel) tamamlandı. Uygulama kodu ve yeni deney henüz yok.

## Sıradaki iş: Phase 2, veri katmanı
1. `configs/data.toml` (beklenen hash, başlıklar, roller) ve git dışı `configs/data.local.toml` (dosya yolu).
2. `src/steelpipe/data/`: `contract.py`, `loader.py`, `quality.py`, `groups.py`.
3. `src/steelpipe/evaluation/splits.py`: 5 kat × 10 tekrar gruplu, seed 0–99 rastgele; üyelik listesi.
4. Sentetik veriyle testler, ardından gerçek dosyada toplu kontrol.
5. `ml-validation-reviewer` incelemesi, sonra protokolü karar 0001'de dondur.

**Kabul:** 833 satır, 142 sipariş, 130 grup (en büyüğü 52) yeniden üretilir; hiçbir grup iki kata düşmez.
Tasarım referansı (kopyalamadan): masaüstü `SteelPipe-Capstone/src/steelpipe_baseline/data.py`, `splits.py`, `membership.py`.

## Bilinmesi gerekenler
- Akma R² tavanı mevcut girdilerle yaklaşık 0.87 (tahmin); 0.85 hedefi sınırda.
- Yeni ortam tarihsel ortamdan daha yeni sürümler kullanıyor (ör. scikit-learn 1.10). Tarihsel 100 tekrar Phase 3'te
  yeniden üretildiğinde küçük farklar beklenir.
- Engelleyen soru yok. Açık sorular: `docs/open_questions.md`.

## Takvim
Özellik dondurma 3 Ocak, rapor ve video 10 Ocak, jüri 13 Ocak, demo 14 Ocak 2027.
