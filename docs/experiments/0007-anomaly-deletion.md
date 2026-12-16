# 0007: Olağan dışı kayıtları silmek işe yarıyor mu?

**Amaç.** Toplantılarda çelişkili anlatılan iki iddiayı ölçmek: aykırı kayıt silme sonucu iyileştirir mi, uyarı alan kayıtların hatası büyük mü?
**Komut.** `python scripts/deletion_effect.py` (önce 0005 bitmiş olmalı)

## Yöntem (sonuçlardan önce yazıldı, 2026-12-15)
- Isolation Forest yalnız eğitim katında kurulur. En olağan dışı %2, %5, %10 eğitim kaydı **yalnız bu deney içinde** çıkarılır.
- Dürüst ölçüm: bütün test kayıtları. Gösterim amaçlı ikinci ölçüm: aynı kuralla test kayıtları da atılırsa skor ne olur?
- Uyarı–hata ilişkisi: her kayıt için, siparişi yeni olsaydı uyarı alır mıydı; seçilen modelin dış kat hatasıyla karşılaştırılır.
- Veri dosyası değişmez; sonuç ne olursa olsun otomatik silme eklenmez (karar 0006).

## Beklenti
1. Eğitimden silmek, bütün test kayıtlarında MAE'yi iyileştirmez (fark 0.5 MPa içinde veya daha kötü).
2. Test kayıtları da atılırsa skor olduğundan iyi görünür.
3. Uyarı alan kayıtların hatası, almayanlardan büyüktür.

## Sonuç
Commit `b32f398`, 33 sn. (Çalışma kopyasında yalnız demo ayarları farklıydı.)

**Bütün test kayıtlarında MAE (MPa). Fark: silinmiş − silinmemiş, %95.**

| Silinen eğitim payı | Çekme, XGBoost | Fark | Akma, Ridge | Fark |
|---|---|---|---|---|
| %0 | 14.02 | | 26.26 | |
| %2 | 14.42 | [−0.01, 1.07] | 26.47 | [0.02, 0.40] |
| %5 | 14.46 | [−0.09, 1.14] | 26.69 | [0.14, 0.75] |
| %10 | 14.69 | [−0.07, 1.61] | 26.76 | [0.11, 0.91] |

Silme hiçbir oranda yardım etmedi; Akma'da küçük ama ayırt edilebilir bir zarar var. Çekme–Ridge ve Akma–XGBoost
birleşimlerinde de hiçbir oran iyileştirmedi.

**Aynı kural test kayıtlarına da uygulanırsa** Çekme MAE'si %10 silmede 14.02'den 12.93'e "iner". Bu bir iyileşme değildir;
zor kayıtlar sınavdan çıkarılmıştır. Toplantılarda anlatılan iyileşmenin nedeni bu olabilir (INFERRED, eski kod yok).

**Uyarı–hata ilişkisi (eski uyarı kuralları; güncel sonuç deney 0008).** Yeni siparişten gelseydi uyarı alacak kayıtlar %17. Seçilen modelin ortalama hatası:

| | Uyarı var | Uyarı yok |
|---|---|---|
| Çekme | 22.2 | 12.7 |
| Akma | 31.7 | 25.5 |

## Beklentiler
Üçü de tuttu. Uyarılar Çekme hatası için bilgi taşıyor; Akma'daki farkın çoğu, nadir kalitelerin daha sık uyarı almasından
gelir (deney 0008: ana kalitelerde yalnız 1.3 MPa). Otomatik silme gerekçesiz (karar 0006 geçerli).
