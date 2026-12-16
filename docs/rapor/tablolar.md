# Rapor için doğrulanmış tablo ve şekiller

`python scripts/report_assets.py` ile deney kayıtlarından üretilir; elle değiştirmeyin. Köşeli parantez: %95 grup bootstrap aralığı. Birim: MPa.

**Raporda mutlaka yazılmalı:** Modeller aynı 833 kayıtla seçildi ve ölçüldü; bağımsız bir son test kümesi yoktur. Akma, R² ≥ 0,85 ve RMSE ≤ 30 hedeflerini tutmuyor.

## Tablo 1. Final modeller, yeni siparişler (deney 0012)

| Hedef | Final model | MAE | RMSE | R² | R² ≥ 0,85 ve RMSE ≤ 30 |
| --- | --- | --- | --- | --- | --- |
| Çekme | XGBoost | 14,0 [12,3; 16,0] | 19,4 [17,0; 21,8] | 0,91 [0,89; 0,93] | Tutuyor |
| Akma | Ridge + XGBoost ort. | 25,5 [22,3; 29,3] | 35,5 [31,4; 39,7] | 0,73 [0,64; 0,79] | **Tutmuyor** |

## Tablo 2. Ayarlanmamış modeller, aynı 50 gruplu bölünme (deney 0012)

| Model | Çekme MAE | RMSE | R² | Akma MAE | RMSE | R² |
| --- | --- | --- | --- | --- | --- | --- |
| Kalite ortalaması | 19,4 [16,0; 23,4] | 28,3 | 0,81 | 28,1 [23,9; 32,9] | 40,2 | 0,65 |
| Ridge | 16,3 [14,3; 18,5] | 21,8 | 0,89 | 26,3 [23,2; 29,9] | 36,1 | 0,72 |
| Random Forest | 14,9 [13,0; 17,1] | 20,5 | 0,90 | 26,4 [23,0; 30,3] | 36,9 | 0,71 |
| LightGBM | 14,6 [12,9; 16,5] | 19,9 | 0,91 | 27,0 [23,6; 30,8] | 37,2 | 0,70 |
| XGBoost | 14,0 [12,3; 16,0] | 19,4 | 0,91 | 26,3 [22,9; 30,1] | 36,8 | 0,71 |
| MLP | 17,8 [15,5; 20,3] | 26,6 | 0,83 | 32,9 [28,7; 37,6] | 46,1 | 0,54 |
| Ridge + XGBoost ort. | 14,5 [12,7; 16,4] | 19,5 | 0,91 | 25,5 [22,3; 29,3] | 35,5 | 0,73 |

## Tablo 3. İç içe ayarlanmış modeller (deney 0005)

Ridge ve ağaç modellerinde belirgin kazanç yok; yalnız MLP iyileşti.

| Model | Çekme MAE | RMSE | R² | Akma MAE | RMSE | R² |
| --- | --- | --- | --- | --- | --- | --- |
| Kalite ortalaması | 19,4 | 28,3 | 0,81 | 28,1 | 40,2 | 0,65 |
| Ridge | 16,6 | 21,9 | 0,89 | 26,2 | 35,9 | 0,72 |
| Random Forest | 14,4 | 19,7 | 0,91 | 26,1 | 36,5 | 0,71 |
| LightGBM | 14,5 | 19,9 | 0,91 | 26,8 | 37,3 | 0,70 |
| XGBoost | 14,2 | 19,6 | 0,91 | 26,5 | 36,8 | 0,71 |
| MLP | 16,4 | 22,6 | 0,88 | 26,9 | 39,1 | 0,67 |

## Tablo 4. Çekme için final seçim (deney 0011)

| Model | Yeni sipariş | Görülmemiş döküm | Zamanda ileri | En kötü göreli hata | Bootstrap payı |
| --- | --- | --- | --- | --- | --- |
| Kalite ortalaması | 19,4 | 21,9 | 16,0 | 1,387 | %0,0 |
| Ridge | 16,4 | 24,9 | 15,8 | 1,291 | %0,0 |
| Random Forest | 14,9 | 20,0 | 15,7 | 1,089 | %0,7 |
| LightGBM | 14,5 | 22,9 | 14,7 | 1,189 | %12,1 |
| **XGBoost** | 14,0 | 19,3 | 14,6 | 1,012 | %67,3 |
| Ridge + XGBoost ort. | 14,4 | 21,0 | 14,5 | 1,090 | %19,9 |

## Tablo 5. Akma için final seçim (deney 0011)

| Model | Yeni sipariş | Görülmemiş döküm | Zamanda ileri | En kötü göreli hata | Bootstrap payı |
| --- | --- | --- | --- | --- | --- |
| Kalite ortalaması | 28,0 | 27,9 | 23,0 | 1,103 | %13,1 |
| Ridge | 26,3 | 27,8 | 23,8 | 1,074 | %29,2 |
| Random Forest | 26,2 | 30,3 | 22,3 | 1,091 | %0,2 |
| LightGBM | 26,7 | 31,7 | 23,0 | 1,139 | %0,0 |
| XGBoost | 26,1 | 30,7 | 22,8 | 1,105 | %0,0 |
| **Ridge + XGBoost ort.** | 25,4 | 28,4 | 22,1 | 1,020 | %57,5 |

## Tablo 6. %90 aralığın ölçülen kapsaması (deney 0012, 0013)

| Hedef | Yeni sipariş | Zamanda ileri | Görülmemiş döküm |
| --- | --- | --- | --- |
| Çekme | %90 | %89 | %74 |
| Akma | %90 | %93 | %83 |

## Tablo 7. XGBoost: rastgele bölünme → siparişe göre bölünme (deney 0003, 0012)

Rastgele bölünmede test kayıtlarının çoğunun siparişi eğitimde de vardır; iyimserdir.

| Hedef | MAE | RMSE | R² |
| --- | --- | --- | --- |
| Çekme | 11,3 → 14,0 | 15,7 → 19,4 | 0,94 → 0,91 |
| Akma | 21,9 → 26,3 | 31,8 → 36,8 | 0,78 → 0,71 |

## Tablo 8. Uyarı alan kayıt oranı, ana kaliteler (deney 0008)

| Yapay bozma | Uyarı alan |
| --- | --- |
| Dayanım kg/mm² yazılmış | %100,0 |
| Çekme ve Akma yer değiştirmiş | %100,0 |
| C on katı | %100,0 |
| Fırın sıcaklığı 100 °C düşük | %99,9 |
| Yanlış kalite adı | %96,2 |
| Doğru kayıt (yanlış alarm) | %10,9 |

## Şekiller

- `sekil-1-modeller`: model karşılaştırması, %95 aralıklarla (deney 0012)

- `sekil-2-secim`: üç genelleme testinde adaylar (deney 0011)

- `sekil-3-kaliteler`: kalite bazında hata (deney 0012)
