# 0004: Ceq formülü ve kalite adı

**Amaç.** Ayarlanmamış Ridge, XGBoost ve MLP ile üç Ceq seçeneğinin (yok, IIW, firma) ve kalite adının etkisini ölçmek.
Betimleyicidir; final özellik seçimi burada değil, deney 0005'in iç katlarında yapılır.
**Komut.** `python -m steelpipe experiment configs/experiment/feature_ablation.toml`

## Beklenti (sonuçlardan önce yazıldı, 2026-12-15)
1. Ceq seçenekleri arasında MAE farkı 0.5 MPa'dan küçük; Ceq zaten diğer girdilerden hesaplanıyor.
2. Kalite adını çıkarmak Ridge'i kötüleştirir, XGBoost'u az etkiler.
3. "Kalite adı çıkarılınca iyileşme" iddiası (REPORTED, eski veri) bu veride doğrulanmaz.
