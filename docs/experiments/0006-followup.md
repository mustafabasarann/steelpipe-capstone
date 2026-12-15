# 0006: Final adayın aralığı, açıklaması ve zor testleri

**Amaç.** Deney 0005'in seçtiği adayı daha zor koşullarda sınamak. **Buradaki hiçbir sonuç modeli değiştirmez.**
**Komut.** `python scripts/phase4_analysis.py`

## Yöntem (sonuçlardan önce yazıldı, 2026-12-15)
- **Kapsama:** her kaydın payı, yalnız diğer katlardaki hatalardan hesaplanır. Ana kaliteler ayrı, nadir kaliteler ortak pay alır.
- **SHAP:** adayın ayarlarıyla 50 dış bölünmede, yalnız görülmemiş kayıtlarda. Tekrarların en düşük ve en yüksek değeri verilir.
- **Görülmemiş döküm:** aynı kalite ve kimyayı paylaşan kayıtlar da aynı kata konur (41 grup). Ayarlanmamış modellerle.
- **Zamana göre:** en yeni siparişler (kayıtların yaklaşık %20'si) test, öncekiler eğitim. Seçim yordamı yalnız eski siparişlerde çalışır. Tek bölünme.

## Beklenti
1. Kapsama genel olarak %90'a yakın (%87–93), kalite bazında %85'in altına inmez.
2. Görülmemiş dökümde hata artar: Çekme MAE'si 14'ten 15–19'a, Akma 26'dan 27–32'ye.
3. En yeni siparişlerde hata, aynı kayıtların olağan testteki hatasından büyüktür.
4. Çekme'de en etkili girdiler kimya ve deformasyon; fırın sıcaklığı alt sıralarda.

## Sonuç
Commit `83ee9d9`, 121 sn. İlk koşu (`b32f398`) bir dosya yolu hatasıyla, sonuç üretmeden durdu; beklentiler değiştirilmedi.

**Kapsama (%90 hedefli, seçim yordamı)**

| Kalite | n | Çekme kapsama | Çekme payı | Akma kapsama | Akma payı |
|---|---|---|---|---|---|
| S215G | 296 | %90.2 | ±17 | %89.8 | ±39 |
| 4238 | 120 | %90.7 | ±35 | %90.2 | ±61 |
| 6044 | 96 | %90.1 | ±23 | %90.3 | ±31 |
| S355J2C | 86 | %89.3 | ±40 | %88.1 | ±75 |
| 6050 | 86 | %90.8 | ±48 | %89.9 | ±86 |
| 1010 | 65 | %90.3 | ±27 | %90.9 | ±39 |
| Nadir 19 kalite | 84 | %91.0 | ±48 | %89.8 | ±69 |
| **Tümü** | 833 | **%90.3** | | **%89.8** | |

Tek bir tekrarda en düşük değer %84.9 (S355J2C, Akma). Pay, uygulamada kullanılan paydır; kapsama ise kaydın kendi katı
dışarıda bırakılarak ölçülür.

**SHAP, görülmemiş kayıtlarda ortalama mutlak etki (MPa; tekrarların en düşük–en yüksek değeri)**

| Çekme (XGBoost) | | Akma (Ridge) | |
|---|---|---|---|
| C | 25.2 (20.9–27.3) | Ceq | 20.3 (20.3–20.4) |
| Ceq | 23.5 (19.0–27.6) | Mn | 19.0 (18.9–19.2) |
| Sç.Def | 10.1 (9.5–10.7) | C | 15.6 (15.6–15.7) |
| Mn | 8.4 (4.8–11.7) | Sç.Def | 12.3 (12.2–12.5) |
| Si | 1.7 (1.2–2.5) | Kalite adı | 10.4 (10.4–10.4) |
| Fırın hızı | 1.6 (1.1–3.1) | Çekme makinesi | 4.4 (4.2–4.5) |
| Kalite adı | 1.2 (0.7–1.8) | Tav fırını | 1.9 (1.6–2.2) |
| Cu | 1.2 (1.0–1.3) | Fırın hızı | 1.8 (1.3–2.3) |
| Fırın sıcaklığı | 1.1 (0.9–1.2) | Si | 1.6 (1.4–1.8) |
| Cr | 1.1 (0.9–1.2) | Ni | 1.1 (0.8–1.3) |
| Çekme makinesi | 0.9 (0.8–1.1) | Fırın sıcaklığı | 1.0 (0.9–1.1) |
| V | 0.8 (0.7–1.1) | Cu | 0.9 (0.8–1.0) |
| Tav fırını | 0.8 (0.7–1.0) | Cr | 0.8 (0.7–0.9) |
| Ni | 0.8 (0.7–0.9) | V | 0.6 (0.4–0.8) |
| Mo | 0.7 (0.7–0.8) | Mo | 0.4 (0.3–0.4) |

C, Mn ve Ceq birlikte değişir; aralarındaki paylaşım modele göre kayar. Tek tek element etkisi olarak yorumlanmamalı.
Arayüz bu yüzden kimyayı tek toplam olarak gösterir. Bunlar ilişkidir, neden-sonuç değildir.
Cu, V ve Mo gibi elementlerde görülen beklenmedik işaretler en çok 1 MPa düzeyindedir; fizik olarak yorumlanmamalı.

**Görülmemiş döküm (41 grup, ayarlanmamış modeller, MAE [%95])**

| Model | Çekme | Akma |
|---|---|---|
| Kalite ortalaması | 21.9 [14.6, 34.0] | 27.9 [20.3, 39.0] |
| Ridge | 24.7 [16.1, 30.0] | 27.7 [21.1, 31.2] |
| XGBoost | 18.9 [16.1, 22.7] | 30.7 [23.8, 34.8] |

**En yeni siparişler (tek bölünme: 562 eğitim, 178 test, 32 sipariş; 93 ilişkili eski kayıt dışarıda)**

| | Çekme MAE | R² | Akma MAE | R² |
|---|---|---|---|---|
| Yordamın eski siparişlerde seçtiği | 13.7 (XGBoost) | 0.92 | 23.2 (Ridge) | 0.71 |
| Aynı kayıtlar, olağan gruplu test | 12.6 | 0.92 | 19.8 | 0.75 |
| Kalite ortalaması | 13.3 | 0.91 | 21.0 | 0.77 |
| XGBoost / LightGBM | 13.7 / 13.7 | 0.92 | 18.8 / 18.6 | 0.76 |

Bu 178 kayıtta Akma için Ridge, altı aile içinde en kötüsü. Tek bir test olduğu ve sonuç görüldükten sonra seçim
değiştirilemeyeceği için aday değişmedi; ama Ridge'in Akma'daki yerinin zayıf olduğunu gösterir ve raporda yazılmalıdır.

## Beklentiler
1. Tuttu.
2. Tuttu: Çekme 18.9; Akma 27.7–30.7.
3. Kısmen: Çekme 13.7'ye karşı 12.6. Akma'daki 23.2–19.8 farkı Ridge'i başka ailelerle karşılaştırıyor; aynı aileyle
   XGBoost ve LightGBM kötüleşmiyor (deney 0009).
4. Tuttu.

## Ek (2026-12-16, model denetimi)
- %90 kapsama yalnız olağan yeni sipariş testi içindir. Görülmemiş dökümde uygulamadaki Çekme payı %66 kapsıyor (deney 0009).
- En yeni siparişlerde Çekme modeli kalite ortalamasını geçmiyor (13.7'ye karşı 13.3, ayırt edilemiyor).
- Kapsama tablosundaki 10 tekrar aynı kayıtları kullanır; tekrarlar arası fark gerçek belirsizlikten küçüktür.
- En yeni sipariş testi zamanın saf etkisi değildir: eğitim daha küçük, kimya ve kalite dağılımı farklıdır. Sipariş
  numarasının zaman sırasını verdiği bir varsayımdır.
