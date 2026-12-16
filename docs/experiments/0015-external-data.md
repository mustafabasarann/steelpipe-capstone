# 0015: Yayımlanmış veri final modelleri iyileştiriyor mu?

**Amaç.** Dış veriyi kullanmanın farklı yollarını final modellerle aynı koşullarda karşılaştırmak. Öncelik Akma, Çekme bozulmadan.
**Komut.** `python scripts/external_data.py`

## Yöntem (sonuçlardan önce yazıldı ve commit edildi, 2026-12-16)
**Referans.** Final modeller (karar 0009): Çekme XGBoost, Akma Ridge + XGBoost ortalaması. Öğrenici her yöntemde aynı kalır,
yalnız dış bilginin giriş yolu değişir.

**Dış kaynaklar** (ayrıntı: `docs/knowledge/external_datasets.md`)
- *Borular:* dört yayımlanmış çeliğin 32 çekme testi, soğuk çekilmiş boru, son ısıl işlem yok. Kimya ve alan küçülmesi belli.
- *Katalog:* Mendeley jmwb9ddd43, düşük alaşım penceresinde 314 satır. Boru yok, fırın bilgisi yok.
- *Yapı elemanları:* Zenodo 19000367, kimyası tam 175 ölçüm. Sıcak haddelenmiş profiller, proses bilgisi yok.

| Yöntem | Ne yapar |
|---|---|
| `tube_law_alone` | Borulara uydurulan yasa, `a + b·Ceq + k·ln(Sç.Def)^n`. Firma verisi kullanmaz |
| `tube_feature` | Yasanın tahmini modele ek girdi olur |
| `tube_residual` | Model yalnız yasanın açıklayamadığı farkı öğrenir (artık öğrenme) |
| `own_law_residual` | Kontrol: aynı denklem, katsayılar firmanın eğitim katından |
| `pooled_tubes` | Boru satırları eğitime tam ağırlıkla eklenir |
| `catalogue_feature`, `catalogue_residual` | Katalogda ön eğitilen Ridge'in tahmini girdi veya başlangıç olur (transfer) |
| `pooled_catalogue`, `weighted_catalogue` | Katalog satırları 1 veya 0.1 ağırlıkla eklenir, kaynak ayrı kategoridir |
| `members_feature` | Yapı elemanlarından öğrenilen kimya etkisi ek girdi olur |

**Testler.** Deney 0011'in üç testi, yeni tohumlarla: A yeni sipariş (tohum 300–319), B görülmemiş döküm (aynı tohumlar), C zamanda
ileri (6 blok, 5 tohum). Ek bilgi olarak D: kalitenin tamamı ve ilişkili siparişleri eğitimden çıkarılır; karara girmez.

**Benimseme kuralı, her hedef ve yöntem ayrı.** Yöntem ancak üç koşul birlikte sağlanırsa "daha iyi" sayılır:
1. A, B veya C'nin en az birinde MAE farkının düzeltilmiş güven aralığı sıfırın altında. Aralık 41 kimya grubundan 20.000
   bootstrap örneğiyle kurulur; 20 karşılaştırma için Bonferroni düzeltmesi yapılır (%99.75 aralık).
2. A, B ve C'nin hiçbirinde MAE %2'den fazla artmaz.
3. Hiçbirinde RMSE %1'den fazla artmaz.

Kuralı geçen dış veri yöntemi, dayanımları karıştırılmış aynı dış veriyle de sınanır. Kazanç orada da görülürse bilgi dış veriden
gelmiyor demektir. Final model yalnız kullanıcı onayıyla değişir.

**Önceden bilinenler, açıkça.** Bu protokol yazılmadan boru yasası 833 kayıtla bir kez karşılaştırıldı (uyumluluk denetimi): Çekme
MAE 22.5, Akma MAE 28.1 MPa. Yani `tube_law_alone` sonucu bir öngörü değildir. Öteki yöntemlerin hiçbiri çalıştırılmadı.
Aynı 833 kayıt önceki deneylerde de kullanıldı; bağımsız test yoktur.

## Beklenti
1. Hiçbir katalog yöntemi kuralı geçmez; `pooled_catalogue` en az bir testte zarar verir.
2. Boru yöntemleri A ve C'de referansla %2 içinde kalır; kazanç çıkarsa B'de ve özellikle D'de çıkar.
3. `own_law_residual`, `tube_residual` kadar iyidir: yararlı olan denklemin biçimidir, dış veri değil.
4. Hiçbir yöntem Akma'da RMSE'yi 30 MPa'nın altına indirmez; sınırı büyük ölçüde ölçüm tekrarı belirliyor.
