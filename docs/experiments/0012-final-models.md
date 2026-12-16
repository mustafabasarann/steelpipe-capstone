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

## Sonuç
0012: commit `ca47f28`, 37 sn. Önceki modellerin sayıları 0002 ve 0004 ile aynı çıktı. 0013: aynı commit.

| Hedef | Model | MAE | RMSE | R² | Hedef (R² ≥ 0.85, RMSE ≤ 30) |
|---|---|---|---|---|---|
| Çekme | XGBoost | 14.0 [12.3, 16.0] | 19.4 [17.0, 21.8] | 0.91 [0.89, 0.93] | Tutuyor |
| Akma | Ridge + XGBoost ortalaması | 25.5 [22.3, 29.3] | 35.5 [31.4, 39.7] | 0.73 [0.64, 0.79] | **Tutmuyor** |

**%90 aralığın kapsaması**

| | Yeni sipariş | Zamanda ileri | Görülmemiş döküm |
|---|---|---|---|
| Çekme | %90 | %89 | %74 (S215G %58) |
| Akma | %90 | %93 | %83 (S215G %77) |

Zamanda ileri testte en düşük kalite 6044: Çekme'de %76. Paylar, seçimde de kullanılan kayıtlardan hesaplandı.

## Beklentiler
Üçü de tuttu. Aralık olağan kullanımda güvenilir, hiç görülmemiş kimyada değil; uygulama bunu model güveni ekranında yazar.
