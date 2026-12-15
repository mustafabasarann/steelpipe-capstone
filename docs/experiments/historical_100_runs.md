# Arşiv: 100 tekrarlı rastgele bölünme

**Kaynak.** `_reference_archive/.../04_Deneyler_100_Run/`, script `robustness_100_runs.py`. Güncel 833 satır.
**Düzen.** Seed 0–99, rastgele 80/20 (666/167), hedef başına ayrı model, katlar içinde medyan/en sık değer doldurma ve
one-hot. Girdi: 8 element, IIW Ceq, Sç.Def, fırın sıcaklığı ve hızı, kalite, fırın, çekme makinesi.
RF 200 ağaç; XGB 200 ağaç, derinlik 4, öğrenme hızı 0.05, örnekleme 0.9; LGBM 200 ağaç, 0.05, 15 yaprak.

## Sonuçlar (ortalama ± standart sapma)
| Hedef | Model | R² | MAE | RMSE |
|---|---|---|---|---|
| Çekme | XGBoost | 0.941 ± 0.010 | 11.30 ± 0.79 | 15.72 ± 1.39 |
| Çekme | RandomForest | 0.937 ± 0.012 | 11.60 ± 0.84 | 16.32 ± 1.51 |
| Çekme | LightGBM | 0.936 ± 0.011 | 11.69 ± 0.88 | 16.33 ± 1.46 |
| Akma | XGBoost | 0.779 ± 0.035 | 21.87 ± 1.46 | 31.80 ± 2.52 |
| Akma | LightGBM | 0.778 ± 0.034 | 22.06 ± 1.48 | 31.86 ± 2.52 |
| Akma | RandomForest | 0.771 ± 0.035 | 22.09 ± 1.48 | 32.36 ± 2.48 |

XGBoost eşikleri kaç bölünmede sağladı: Çekme'de R² ≥ 0.85 ve RMSE ≤ 30 için 100/100. Akma'da R² ≥ 0.85 için 1/100,
RMSE ≤ 30 için 26/100. Akma'da üç model pratikte ayırt edilemiyor (XGB en düşük MAE: 42/100).

## Durum
- VERIFIED: özet dosyası ham 600 satırdan yeniden hesaplandı (fark < 1e-14).
- Eğitim yeniden çalıştırılmadı; üyelik, tahmin ve model saklanmamış. Yeniden üretim Phase 3 işi.

## Sınırlama
Bölünmeler bağımsız değil, aynı 833 satırdan geliyor. Testin ortalama %94.4'ünün siparişi eğitimde de var; bu skorlar
yeni siparişe genellemeyi göstermez (karar 0001).
