# 0012–0013: Final modellerin ölçümü

**Amaç.** Deney 0011'in seçtiği modelleri dondurulmuş 50 bölünmede ölçmek (0012; uygulamanın hata payları buradan gelir) ve
payların daha zor durumlarda ne kadar tuttuğunu göstermek (0013).
**Komutlar.** `python -m steelpipe experiment configs/experiment/final_grouped.toml`, `python scripts/final_checks.py`

## Yöntem (sonuçlardan önce yazıldı, 2026-12-16)
- 0012: karar 0001'in bölünmeleri; ayarlanmamış yedi model ve Ridge + XGBoost ortalaması. **Seçimi değiştirmez.**
- 0013: 0012'nin %90 payları, 0011'in B (görülmemiş döküm) ve C (zamanda ileri) testlerindeki tahminlere uygulanır.
- Seçim bu kayıtlarla yapıldığı için hiçbiri bağımsız test değildir.

## Beklenti
1. Çekme (XGBoost) MAE 14.0, R² 0.91; Akma (ortalama) MAE yaklaşık 25.5, R² 0.72–0.74.
2. Akma, R² ≥ 0.85 ve RMSE ≤ 30 hedeflerini tutmaz.
3. Kapsama olağan testte %89–91, C'de %85'in üstünde, B'de %85'in altında.
