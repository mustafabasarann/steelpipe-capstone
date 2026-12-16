# 0009: Final modeller

**Durum.** Kabul, 2026-12-16. Kullanıcı kararı devretti: "En iyi bilimsel kararı kendin ver"; hedefler için ayrı model serbest.

| Hedef | Final model | Ayar |
|---|---|---|
| Çekme | **XGBoost** | Ayarlanmamış: 200 ağaç, derinlik 4, öğrenme hızı 0.05 |
| Akma | **Ridge ve XGBoost'un eşit ağırlıklı ortalaması** | Ayarlanmamış: Ridge alpha 1.0, aynı XGBoost |

İkisi de IIW Ceq ve kalite adını kullanır.

## Nasıl seçildi
Kural, deney 0011'den önce yazılıp commit edildi (`215905b`): yeni sipariş, görülmemiş döküm ve zamanda ileri testlerinde en
kötü göreli hatası en düşük olan aday; yakınsa daha sade olan. 20 yeni tohum, 6 zaman bloğu. İlk önerim (iki hedefte XGBoost)
ve ondan önceki geçici seçim (Akma'da ayarlanmış Ridge) böylece değişti.

## Neden
- **Çekme:** XGBoost iki testte en iyi, üçüncüde en iyiden %1 geride.
- **Akma:** tek modellerin her biri bir yerde kaybediyor: XGBoost görülmemiş dökümde (30.7, Ridge 27.8), Ridge zamanda ileri
  testte (23.8, XGBoost 22.8). Ortalama yeni siparişte (25.4) ve zamanda ileri testte (22.1) en iyi, görülmemiş dökümde (28.4)
  en iyiden %2 geride.
- **Ayarlama yok:** olağan testte kazanç getirmedi, yeni kimyada Çekme hatasını artırdı (deney 0005, 0010).

## Ne kadar güvenilir
- Kimya gruplarının yeniden örneklenmesinde kural Çekme'de %67, Akma'da %57.5 aynı modeli seçti. Seçim şansa göre belirgin
  daha iyi, ama kesin değil. Akma'da ikinci sırada Ridge var (%29).
- Ortalamanın Ridge ve XGBoost'a göre MAE kazancı 0.8 MPa: [0.1, 1.4] ve [0.1, 1.5]. Kimya gruplarıyla Ridge farkı
  [−0.4, 1.4], yani sınırda.
- **Bağımsız son test yok.** Aynı 833 kayıt önceki deneylerde de kullanıldı. Gerçek sınama firmadan gelecek yeni siparişlerdir.
- **Akma, R² ≥ 0.85 ve RMSE ≤ 30 hedeflerini tutmuyor** (0.73 ve 35.5). Çekme tutuyor (0.91 ve 19.4).

## Ne zaman yeniden bakılır
Çift çekim, çap veya et kalınlığı verisi gelirse, ya da yeni siparişlerde hata bu aralıkların dışına çıkarsa.
