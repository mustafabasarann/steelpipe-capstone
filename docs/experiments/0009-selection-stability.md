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
