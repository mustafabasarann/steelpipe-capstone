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
