# 0002–0003: Referans modeller

**Amaç.** Ayarlanmamış referans modellerin yeni siparişlerdeki hatasını ölçmek (0002, gruplu) ve tarihsel 100 tekrarı
yeniden üretmek (0003, rastgele). Özellikler ve ağaç ayarları arşivle aynı; iki deney arasında yalnız bölünme değişir.

**Komutlar.**
`python -m steelpipe experiment configs/experiment/reference_grouped.toml`
`python -m steelpipe experiment configs/experiment/historical_random.toml`

## Beklenti (sonuçlardan önce yazıldı, 2026-12-15)
1. 0003 ortalamaları arşivden en çok 0.5 MPa MAE ve 0.01 R² sapar; kütüphane sürümleri farklı.
2. Gruplu hata rastgele hatadan belirgin yüksek çıkar.
3. Ağaç modelleri kalite ortalamasını geçer. Akma'da ağaç modelleri birbirinden ayırt edilemez.
4. Akma, gruplu ölçümde R² ≥ 0.85 ve RMSE ≤ 30 hedeflerini tutmaz.

Denetçi Phase 2'de tek bir Random Forest'ın gruplu Akma R²'sini yaklaşık 0.715 ölçmüştü; 2 ve 4 bu bilgiyle yazıldı.
