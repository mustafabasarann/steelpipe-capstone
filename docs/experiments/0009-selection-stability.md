# 0009: Seçim rastgele tohuma ne kadar bağlı?

**Amaç.** Bağımsız model denetimi (2026-12-15), Akma'daki Ridge seçiminin tek bir rastgele tohuma bağlı olduğunu bildirdi:
8 tohumda Random Forest 5, XGBoost 2, Ridge 1. Bu iddiayı başka tohumlarla sınamak ve 0006'daki üç eksiği kapatmak.
**Komut.** `python scripts/selection_stability.py`

## Yöntem (sonuçlardan önce yazıldı, 2026-12-15)
1. **Tohumlar.** 0005'in "tüm kayıtlarda seçim" adımı 101–110 tohumlarıyla, iki hedef ve altı aile için tekrarlanır. Tohum
   iç katları ve aramayı değiştirir. Denetçi 1–8, deney 0005 ise 0 kullandı; bunlar sonuca katılmaz.
2. **Öneri kuralı.** Ölçüt değişmez (iç gruplu MAE), yalnız 10 tohumun ortalaması alınır. Her hedefte ortalaması en düşük aile
   önerilir; ayarı, o ailenin iç MAE'si ortancaya en yakın (eşitlikte düşük olan) tohumundan gelir. Dış katlar kullanılmaz.
3. **En yeni siparişler.** 0006'daki tek koşu aynı tohumla (77) yinelenir; aynı aile kendi olağan sonucuyla ve kalite
   ortalamasıyla eşli karşılaştırılır (20.000 grup bootstrap).
4. **Görülmemiş döküm.** Uygulamadaki %90 paylar, sunulan ayarlarla 41 kimya grubunda sınanır. Ayarlar tüm kayıtlarla
   seçildiği için bu sayı hafif iyimserdir.

**Bu deney modeli kendiliğinden değiştirmez.** Tek tohum yerine ortalama kullanmak protokol değişikliğidir ve denetçinin Akma
sonucu görüldükten sonra yazıldı. Sonuç yalnız kullanıcıya öneridir; final modeli kullanıcı onaylar.

## Beklenti
1. Çekme'de en çok XGBoost seçilir. 2. Akma'da seçim tohumla değişir, Ridge çoğunlukta olmaz.
3. Akma'da ilk üç ailenin ortalama iç MAE farkı 0.5 MPa'dan küçüktür. 4. Görülmemiş dökümde kapsama %90'ın altındadır.

## Sonuç
Commit `69b2767`, 868 sn.

**Tüm kayıtlarda seçim, 10 tohum**

| Aile | Çekme: kaç kez | Ortalama iç MAE (SS) | Akma: kaç kez | Ortalama iç MAE (SS) |
|---|---|---|---|---|
| XGBoost | 9 | 13.72 (0.37) | 4 | 25.36 (0.22) |
| Random Forest | 1 | 14.21 (0.19) | 2 | 25.44 (0.20) |
| LightGBM | 0 | 14.07 (0.33) | 2 | 25.59 (0.28) |
| Ridge | 0 | 16.54 (0.12) | 1 | 25.68 (0.16) |
| MLP | 0 | 15.86 (0.22) | 1 | 25.77 (0.21) |
| Kalite ortalaması | 0 | 19.56 (0.07) | 0 | 28.23 (0.13) |

Akma'da ilk beş aile arasındaki fark 0.4 MPa; tek tohumluk oynama 0.2–0.3 MPa. Deney 0005'in Ridge seçimi bu yüzden tesadüfe
yakındır. Kural iki hedefte de XGBoost'u önerir (Firma Ceq'i, kalite adı yok).

**En yeni siparişler, aynı aile (MAE)**

| | Çekme yeni / olağan | Akma yeni / olağan | Akma, kalite ortalamasından farkı [%95] |
|---|---|---|---|
| Kalite ortalaması | 13.3 / 13.5 | 21.0 / 20.6 | |
| Ridge | 16.2 / 15.4 | 23.2 / 21.0 | [−1.9, 5.4] |
| Random Forest | 13.5 / 12.9 | 19.9 / 19.3 | [−3.3, 1.3] |
| LightGBM | 13.7 / 12.6 | 18.6 / 18.7 | [−4.7, −0.2] |
| XGBoost | 13.7 / 12.6 | 18.8 / 19.3 | [−4.1, 0.0] |

Çekme'de hiçbir model bu 178 kayıtta kalite ortalamasından ayırt edilemiyor.

**Görülmemiş döküm, uygulamadaki ayarlar:** Çekme MAE 24.4, kapsama %66 (S215G'de %30). Akma MAE 28.2, kapsama %84.

## Beklentiler
Dördü de tuttu (3: XGBoost, Random Forest ve LightGBM arası 0.23 MPa).
