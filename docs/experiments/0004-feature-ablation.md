# 0004: Ceq formülü ve kalite adı

**Amaç.** Ayarlanmamış Ridge, XGBoost ve MLP ile üç Ceq seçeneğinin (yok, IIW, firma) ve kalite adının etkisini ölçmek.
Betimleyicidir; final özellik seçimi burada değil, deney 0005'in iç katlarında yapılır.
**Komut.** `python -m steelpipe experiment configs/experiment/feature_ablation.toml`

## Beklenti (sonuçlardan önce yazıldı, 2026-12-15)
1. Ceq seçenekleri arasında MAE farkı 0.5 MPa'dan küçük; Ceq zaten diğer girdilerden hesaplanıyor.
2. Kalite adını çıkarmak Ridge'i kötüleştirir, XGBoost'u az etkiler.
3. "Kalite adı çıkarılınca iyileşme" iddiası (REPORTED, eski veri) bu veride doğrulanmaz.

## Sonuç
Commit `9d701ef`, 56 sn, dondurulmuş gruplu bölünmeler. MAE (MPa), kalite adı var / yok:

| Hedef | Model | Ceq yok | IIW | Firma formülü |
|---|---|---|---|---|
| Çekme | Ridge | 16.3 / 17.2 | 16.3 / 17.2 | 16.3 / 17.2 |
| Çekme | XGBoost | 14.2 / 14.2 | 14.0 / 14.0 | **13.6 / 13.5** |
| Çekme | MLP | 17.8 / 18.1 | 17.8 / 17.9 | 17.7 / 17.9 |
| Akma | Ridge | 26.3 / 26.7 | 26.3 / 26.7 | 26.3 / 26.7 |
| Akma | XGBoost | 26.3 / 26.2 | 26.3 / 26.2 | 26.8 / 26.7 |
| Akma | MLP | 32.5 / 32.7 | 32.9 / 32.7 | 32.9 / 32.7 |

Farklar (`steelpipe compare`, MAE, %95):
- Çekme, XGBoost, IIW − firma formülü: 0.45 [0.01, 1.03]. Küçük ve sınırda bir kazanç.
- Akma, XGBoost, IIW − firma formülü: −0.49 [−1.18, 0.04]. Yön ters, sıfırdan ayırt edilemiyor.
- Kalite adını çıkarmanın XGBoost'a etkisi: Çekme 0.03, Akma 0.09 MPa iyileşme; ikisi de sıfırdan ayırt edilemiyor.
- Kalite adını çıkarmak Ridge'i Çekme'de 0.85 [−0.27, 1.86] MPa kötüleştiriyor; ayırt edilemiyor.

## Beklentiler
1. Kısmen: farklar küçük, ama XGBoost Çekme'de "Ceq yok − firma" farkı 0.6 MPa ile beklenen 0.5 sınırını az aşıyor.
2. Nokta değerleri beklenen yönde, farklar belirsizlik içinde.
3. Tuttu: "kalite adı çıkarılınca iyileşme" bu veride **doğrulanmadı**. XGBoost adı kullanmasa da aynı bilgiyi kimyadan alıyor.

Ayarlanmamış MLP belirgin biçimde geride; ayarlanmış hali deney 0005'te.
