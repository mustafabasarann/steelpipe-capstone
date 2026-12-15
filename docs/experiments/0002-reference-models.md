# 0002–0003: Referans modeller

**Amaç.** Ayarlanmamış referans modellerin yeni siparişlerdeki hatasını ölçmek (0002, gruplu) ve tarihsel 100 tekrarı
yeniden üretmek (0003, rastgele). Özellikler ve ağaç ayarları arşivle aynı; iki deney arasında yalnız bölünme değişir.

**Komutlar.**
`python -m steelpipe experiment configs/experiment/reference_grouped.toml`
`python -m steelpipe experiment configs/experiment/historical_random.toml`

## Beklenti (sonuçlardan önce yazıldı, 2026-12-15)
1. 0003 ortalamaları arşivden en çok 0.5 MPa MAE ve 0.01 R² sapar; kütüphane sürümleri farklı.
2. Gruplu hata rastgele hatadan belirgin yüksek çıkar.
3. Ağaç modelleri kalite ortalamasını geçer. Akma'da ağaç modelleri birbirinden ayırt edilemez.
4. Akma, gruplu ölçümde R² ≥ 0.85 ve RMSE ≤ 30 hedeflerini tutmaz.

Denetçi Phase 2'de tek bir Random Forest'ın gruplu Akma R²'sini yaklaşık 0.715 ölçmüştü; 2 ve 4 bu bilgiyle yazıldı.

## Sonuç 0002: gruplu (ana ölçüm)
Commit `10ec54f`, 25 sn. 10 tekrarın ortalaması; köşeli parantez gruplar üzerinden bootstrap %95 aralığı.

| Hedef | Model | MAE | RMSE | R² |
|---|---|---|---|---|
| Çekme | Kalite ortalaması | 19.4 [16.0, 23.4] | 28.3 [23.7, 33.3] | 0.81 [0.75, 0.86] |
| Çekme | Ridge | 16.3 [14.3, 18.5] | 21.8 [19.2, 24.2] | 0.89 [0.85, 0.92] |
| Çekme | Random Forest | 14.9 [13.0, 17.1] | 20.5 [18.1, 23.0] | 0.90 [0.87, 0.92] |
| Çekme | LightGBM | 14.6 [12.9, 16.5] | 19.9 [17.6, 22.3] | 0.91 [0.88, 0.93] |
| Çekme | XGBoost | **14.0** [12.3, 16.0] | 19.4 [17.0, 21.8] | 0.91 [0.89, 0.93] |
| Akma | Kalite ortalaması | 28.1 [23.9, 32.9] | 40.2 [34.9, 45.8] | 0.65 [0.54, 0.73] |
| Akma | Ridge | **26.3** [23.2, 29.9] | 36.1 [32.2, 40.3] | 0.72 [0.62, 0.78] |
| Akma | Random Forest | 26.4 [23.0, 30.3] | 36.9 [32.6, 41.5] | 0.71 [0.61, 0.77] |
| Akma | LightGBM | 27.0 [23.6, 30.8] | 37.2 [33.0, 41.4] | 0.70 [0.61, 0.76] |
| Akma | XGBoost | 26.3 [22.9, 30.1] | 36.8 [32.6, 41.1] | 0.71 [0.62, 0.77] |

**Eşleştirilmiş MAE farkları.** `steelpipe compare 0002-reference-grouped`, 200.000 örnekleme. Pozitif fark, ilk modelin
daha kötü olduğunu gösterir. "Kimya grupları" aynı kalite ve kimyayı da birleştirir (41 grup); daha temkinli bir kontroldür.

| Hedef | Karşılaştırma | Fark (MPa) | Sipariş grupları, %95 | Kimya grupları, %95 |
|---|---|---|---|---|
| Çekme | Ridge − XGBoost | 2.32 | 1.19…3.34 | 0.82…3.25 |
| Çekme | Random Forest − XGBoost | 0.92 | 0.36…1.55 | 0.28…2.61 |
| Çekme | LightGBM − XGBoost | 0.57 | −0.01…1.13 | −0.17…1.30 |
| Çekme | Kalite ortalaması − XGBoost | 5.38 | 3.16…7.95 | 1.96…11.67 |
| Akma | Kalite ortalaması − Ridge | 1.80 | −0.02…3.86 | −1.05…5.97 |
| Akma | Kalite ortalaması − Random Forest | 1.66 | 0.02…3.45 | −0.28…4.70 |
| Akma | Kalite ortalaması − XGBoost | 1.76 | 0.11…3.67 | −0.15…4.76 |
| Akma | Ridge − XGBoost | −0.04 | −1.42…1.23 | −2.24…1.22 |
| Akma | LightGBM − XGBoost | 0.73 | 0.09…1.34 | −0.03…1.46 |

Çekme'de öğrenen modellerin üstünlüğü sağlam. **Akma'da hiçbir modelin basit kalite ortalamasına üstünlüğü sağlam değil:**
fark yaklaşık 1.8 MPa ve temkinli kontrolde sıfırdan ayırt edilemiyor.

**Seçim sınırda.** Protokoldeki 2000 örnekleme kararlı değil: sonuç, rastgele başlangıca göre değişiyor. Akma'da kural
başlangıçların %45'inde Ridge, %55'inde kalite ortalaması seçiyor; Çekme'de %67'sinde LightGBM. Dondurulmuş kural (seed 0)
Ridge ve LightGBM verdi, geçici model bunları kullanıyor. Örnekleme sayısını artırmak protokol değişikliğidir ve
kullanıcı onayı bekliyor (`docs/open_questions.md` 14).

**Gürültüye göre.** RMSE, tekrar standart sapmasının Çekme'de 2.2 (XGBoost), Akma'da 1.45 (Ridge) katı. Bir tekrar standart
sapması içinde kalan tahmin: Çekme %45, Akma %60.

**Kalite bazında MAE (MPa).**

| Kalite | Kayıt | Grup | Çekme, XGBoost | Akma, Ridge | Akma, kalite ortalaması |
|---|---|---|---|---|---|
| S215G | 296 | 28 | 8.4 | 21.3 | 19.2 |
| 4238 | 120 | 31 | 17.0 | 27.8 | 31.1 |
| 6044 | 96 | 14 | 10.7 | 15.3 | 14.8 |
| S355J2C | 86 | 26 | 17.8 | 38.3 | 39.4 |
| 6050 | 86 | 21 | 22.7 | 40.7 | 47.3 |
| 1010 | 65 | 18 | 11.7 | 20.1 | 19.8 |

**Hata payı.** Arayüz, gruplu testte hataların %90'ını kapsayan payı gösterir. Genel pay az kayıtlı 19 kalitede yetersizdi
(Çekme'de %73, Akma'da %83 kapsama); bu kaliteler artık kendi ortak payını kullanır (Çekme ±50, Akma ±67 MPa).

## Sonuç 0003: tarihsel rastgele bölünme
38 sn. LightGBM 100 bölünmenin hepsinde arşivle aynı. XGBoost ve Random Forest ortalamaları MAE'de en çok 0.02 MPa, R²'de
en çok 0.0004 sapıyor (tek bölünmede en çok 0.70 MPa). Arşiv sonuçları böylece **yeniden üretildi (VERIFIED)**.

| XGBoost | Rastgele | Gruplu |
|---|---|---|
| Çekme MAE / RMSE / R² | 11.3 / 15.7 / 0.94 | 14.0 / 19.4 / 0.91 |
| Akma MAE / RMSE / R² | 21.9 / 31.8 / 0.78 | 26.3 / 36.8 / 0.71 |

Not: 0003 bölünme başına metriklerin ortalaması, 0002 tekrar başına birleştirilmiş metriktir (karar 0001).

## Beklentiler
1. Arşiv yeniden üretildi: **tuttu**. 2. Gruplu hata daha yüksek: **tuttu**.
3. **Kısmen.** Çekme'de ağaçlar kalite ortalamasını geçti. Akma'da üstünlükleri sınırda. "Ağaçlar birbirinden ayırt
edilemez" beklentisi tam tutmadı: LightGBM, XGBoost'tan az da olsa kötü (0.09…1.34).
4. Akma hedefleri tutmadı (en iyi R² 0.72, RMSE 36.1): **beklendiği gibi**. Çekme'nin nokta değerleri iki hedefi de sağlıyor.

## Yorum ve sınırlama
- Akma'da karmaşık model fark yaratmıyor. Eksik bilgi (çift çekim, geometri) daha olası darboğaz (INFERRED).
- Aralıklar biraz dar: modelin başka siparişlerle yeniden eğitilmesinden gelen oynamayı ve gruplar arası benzerliği içermez.
  Kimya gruplarıyla Ridge Akma MAE aralığı 23.2–29.9 yerine 20.5–33.6 (denetçi hesabı).
- Modeller ayarlanmadı.
- **Fırın sıcaklığı.** Ridge, +10 °C için Akma'yı 2.6 MPa artırıyor. Veride kalite içi ilişki +2.1 MPa [−0.6, 6.9]; sıfırdan
  ayırt edilemiyor ve karıştırıcı etken dışlanamıyor. Kayıtların %89'u 925–935 °C arasında, yani veri sıcaklık etkisini
  öğretmeye elverişli değil (denetçi hesabı). Nedensel yorum yapılmaz. Phase 6'da sıcaklık güvenilir bir ayar kolu gibi
  sunulmamalı: gözlenen aralıktaki etkisi (6–25 MPa) hata payının altında.

## Bağımsız denetim
Denetçi tabloları kendi koduyla yeniden hesapladı, 4 katta modelleri baştan eğitip tahminleri doğruladı (Random Forest hariç)
ve sızıntı bulmadı. Düzeltilenler: sınırda kalan seçimin açıkça yazılması, tüm çiftlerin karşılaştırılması, az kayıtlı
kalitelerin hata payı, arayüz metinleri. Denetçinin testlerden kaçırabildiği hatalar geçici bir kopyada yeniden denendi;
güçlendirilen testler 13 hatanın 13'ünü yakaladı.
