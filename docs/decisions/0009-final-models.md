# 0009: Final modeller

**Durum.** Öneri, 2026-12-16. **Kullanıcı onayı bekliyor.** Onaya kadar uygulama deney 0005'in geçici seçimini kullanır.

## Öneri
Çekme ve Akma için **ayarlanmamış XGBoost** (deney 0002: 200 ağaç, derinlik 4, öğrenme hızı 0.05, IIW Ceq, kalite adı var).

## Neden
1. **Eşdeğer ve daha sade.** Karar 0008, madde 3: eşdeğerlik sınırı en iyi MAE'nin %5'i (Çekme 0.7, Akma 1.3 MPa). Ayarlanmış
   yordama göre farkın üst sınırı 0.2 ve 0.4 MPa.
2. **Ayarı sonuçlardan önce belliydi.** Ayar seçimi yapılmadığı için hata tahmininde ayar iyimserliği yok.
3. **Yeni kimyada daha sağlam.** Çekme MAE'si 18.8; ayarlanmış seçeneklerde 24.4 ve 28.1 (deney 0010).
4. **Akma'da Ridge tesadüfi bir seçimdi** (10 tohumda 1 kez, deney 0009) ve en yeni siparişlerde en kötüydü.

## Öneriye karşı olanlar
- Deney 0009'un önceden yazılmış kuralı ayarlanmış, kalite adı kullanmayan XGBoost'u gösteriyor. Bu öneri ondan **sonuçlar
  görüldükten sonra** ayrılıyor; raporda açıkça yazılmalı.
- Akma'da Ridge görülmemiş dökümde biraz daha iyi (28.2'ye karşı 29.8) ve RMSE'si 0.7 MPa düşük; farklar ayırt edilemiyor.
- Akma hedefi (R² ≥ 0.85, RMSE ≤ 30) hiçbir modelle tutmuyor.

## Onaydan sonra
`configs/model.toml`: `status = "final"`, deney `0002-reference-grouped`, iki hedef `xgboost`. Yeniden `train`, tüm testler,
belgelerdeki final sayılar: Çekme MAE 14.0 [12.3, 15.9], R² 0.91; Akma MAE 26.3 [23.0, 30.1], R² 0.71.
