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

## Sonuç (VERIFIED)
Commit `dfe0724`, temiz çalışma ağacı, bir kez çalıştırıldı, 337 sn. Kayıt: `artifacts/experiments/0015-external-data/`.

**Hiçbir yöntem, hiçbir hedefte kuralı geçmedi.** Düzeltilmiş aralığı sıfırın altında kalan tek bir karşılaştırma yok. Final modeller
değişmiyor. Kuralı geçen olmadığı için karıştırılmış veriyle kontrol yapılmadı.

MAE (MPa), parantezde referansa göre fark:

| Yöntem | Çekme A | Çekme B | Çekme C | Akma A | Akma B | Akma C |
|---|---|---|---|---|---|---|
| **Final model (referans)** | 14.0 | 19.1 | 14.6 | 25.4 | 28.2 | 22.1 |
| `tube_law_alone` | 22.5 (+60%) | 22.5 (+18%) | 22.5 (+54%) | 28.1 (+10%) | 28.1 (−0%) | 25.9 (+17%) |
| `tube_feature` | 13.6 (−3%) | 23.8 (+24%) | 14.5 (−1%) | 25.5 (+0%) | 29.1 (+3%) | 22.4 (+1%) |
| `tube_residual` | 14.2 (+1%) | 18.6 (−3%) | 14.5 (−1%) | 25.9 (+2%) | 28.0 (−1%) | 22.2 (+0%) |
| `own_law_residual` | 14.6 (+4%) | 20.8 (+9%) | 15.1 (+3%) | 25.8 (+1%) | 27.2 (−3%) | 22.4 (+1%) |
| `pooled_tubes` | 14.7 (+5%) | 26.5 (+39%) | 15.0 (+3%) | 26.1 (+3%) | 34.2 (+22%) | 23.1 (+4%) |
| `catalogue_feature` | 14.2 (+1%) | 19.7 (+3%) | 14.5 (−1%) | 25.4 (+0%) | 28.2 (+0%) | 22.1 (−0%) |
| `catalogue_residual` | 14.8 (+5%) | 23.3 (+22%) | 15.2 (+4%) | 25.7 (+1%) | 29.6 (+5%) | 22.4 (+1%) |
| `pooled_catalogue` | 14.6 (+4%) | 21.9 (+15%) | 15.8 (+8%) | 26.2 (+3%) | 27.8 (−1%) | 22.7 (+3%) |
| `weighted_catalogue` | 14.3 (+2%) | 24.6 (+29%) | 14.6 (−0%) | 25.7 (+1%) | 28.4 (+1%) | 22.2 (+0%) |
| `members_feature` | 14.1 (+0%) | 19.8 (+3%) | 14.4 (−1%) | 25.4 (+0%) | 27.5 (−2%) | 22.1 (−0%) |

Referansın RMSE / R² değerleri: Çekme A 19.4 / 0.91, B 24.4 / 0.86, C 19.5 / 0.90; Akma A 35.4 / 0.73, B 37.1 / 0.70, C 31.3 / 0.77.
Akma A'da en düşük RMSE yine referansın düzeyinde (35.4). Kalite bazında hatalar kayıtta; Akma'da en zor kaliteler S355J2C
(37.9) ve 6050 (41.2); ek girdi ve artık öğrenme bunları en çok 1.1 MPa değiştiriyor.

**Düzeltmeye rağmen anlamlı zarar:** Çekme B'de `pooled_catalogue` (+0.30 … +3.70) ve `catalogue_feature` (+0.12 … +0.88);
Çekme A ve C'de `tube_law_alone`.

**D, hiç görülmemiş kalite (karara girmez, keşif).** Final model Çekme 28.1, Akma 35.0. Yalnız yayınlardan kurulan yasa 22.5 ve 28.1;
`tube_residual` Çekme 20.0 (−29%, düzeltmesiz %95 aralık −21.0 … −1.9, düzeltilmiş −29.6 … +0.7), Akma 34.0. Kazancın %64'ü tek
bir kaliteden geliyor (6044: 67.6 → 22.8); o çıkarılınca 22.9 → 19.6, 4238 ve 6050 ise yaklaşık 1 MPa kötüleşiyor. Bu bir ipucudur, kanıt
değildir. Aynı 833 kayıtla yeniden denenirse seçim yanlılığı büyür; sınaması firmadan gelecek yeni kalitelerle yapılmalı.

## Beklentiler
1. **Tuttu.** 2. **Kısmen:** `tube_feature` ve `tube_residual` Akma'da %2 içinde; ama `tube_feature` Çekme B'yi %24, `pooled_tubes` iki
hedefte de B'yi %22–39 bozdu. 3. **Çekme'de tutmadı, Akma'da kabaca tuttu:** Çekme'de yayın
katsayıları dört testte de firma katsayılarından düşük hata verdi, Akma'da fark küçük ve karışık yönlü (farklar sınanmadı). 4. **Tuttu.**

## Yorum
- Dış satırlar başka üretim durumundan geldiği için yeni bilgi yerine kayma ekliyor olabilir (INFERRED). Zarar en çok "görülmemiş döküm" testinde: model, yabancı kimyalara en çok orada yaslanıyor (INFERRED).
- Akma'da sınır, veri miktarından çok ölçülmeyen değişkenler ve tekrar saçılımı olabilir (INFERRED): aynı girdili kayıtların standart
  sapması 24.8 MPa (deney 0001). Aynı girdileri taşıyan dış veri bu saçılımı azaltmaz; firmadan gelecek bilgi (çift çekim, ölçü, ölçüm yöntemi) giderebilir.

**Sınırlar.** Boru yasası 4 çeliğe dayanıyor. 41 kimya grubunun 4'ü kayıtların %74'ünü içeriyor, bu yüzden uç aralıklar kabadır.
Kural üç testten herhangi birini kabul ettiği için katı sayım 20 değil 60'tır; sonuç değişmiyor. Katalogdaki 77 tekrar satır
`pooled_catalogue` içinde fazla ağırlık alıyor. Bootstrap modeli yeniden eğitmez, yalnız kimya gruplarını örnekler. "Fark bulunmadı",
"fark yok" demek değildir: Çekme B'de aralıklar geniş. Bağımsız test yoktur.
