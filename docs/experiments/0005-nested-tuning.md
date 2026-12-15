# 0005: İç içe ayarlama ve model seçimi

**Amaç.** Altı model ailesini ayarlamak ve "ayarla, en iyisini seç" yordamının tamamını yeni siparişlerde tarafsız ölçmek.
**Komut.** `python -m steelpipe tune configs/experiment/nested_tuning.toml`

## Yöntem (sonuçlardan önce donduruldu, 2026-12-15)
- **Dış katlar:** dondurulmuş 5 kat × 10 tekrar. Yalnız ölçüm için.
- **İç katlar:** her dış eğitim kümesinde 4 kat, aynı grup tanımı ve kalite dengesi.
- **Arama:** aile başına 40 Optuna denemesi (TPE). Ceq seçeneği ve kalite adı da aranır. İlk deneme ayarlanmamış ayardır.
- **Seçim:** en düşük iç MAE (karar 0008). Her dış katta başka model seçilebilir; `selected` satırı bu yordamın hatasıdır.
- **Final aday:** aynı yordam tüm kayıtlarda bir kez çalıştırılır. Dış kat sonuçları adayı değiştirmek için kullanılmaz.
- Aileler: kalite ortalaması, Ridge, Random Forest, LightGBM, XGBoost, MLP.

## Beklenti
1. Ayarlama Çekme MAE'sini (14.0) en çok 1 MPa, Akma MAE'sini (26.3) en çok 1.5 MPa iyileştirir.
2. Akma, R² ≥ 0.85 ve RMSE ≤ 30 hedeflerini tutmaz.
3. MLP, ağaç modellerini geçmez.
4. Akma'da seçilen aile katlar arasında değişir; modeller birbirine yakın.

## Sonuç
Commit `9d701ef`, 2097 sn, 510 arama ve 102 ayarsız kalite ortalaması. Kayıttaki `git_dirty` işareti, koşu başlarken
commit edilmemiş iki yeni dosyadan gelir (`intervals.py`, `sensitivity.py`; bu deney onları kullanmaz);
ayarlama, model, özellik ve bölünme kodu bu commit'ten sonra değişmedi (git farkıyla doğrulandı).

Dış katlarda hata (MPa, %95 grup bootstrap aralığı):

| Model | Çekme MAE | RMSE | R² | Akma MAE | RMSE | R² |
|---|---|---|---|---|---|---|
| Kalite ortalaması | 19.4 [16.0, 23.4] | 28.3 | 0.81 | 28.1 [23.9, 32.9] | 40.2 | 0.65 |
| Ridge | 16.6 [14.6, 18.6] | 21.9 | 0.89 | 26.2 [23.1, 29.8] | 35.9 | 0.72 |
| Random Forest | 14.4 [12.7, 16.4] | 19.7 | 0.91 | 26.1 [22.6, 30.2] | 36.5 | 0.71 |
| LightGBM | 14.5 [12.8, 16.5] | 19.9 | 0.91 | 26.8 [23.1, 31.0] | 37.3 | 0.70 |
| XGBoost | 14.2 [12.6, 16.2] | 19.6 | 0.91 | 26.5 [23.0, 30.5] | 36.8 | 0.71 |
| MLP | 16.4 [14.6, 18.5] | 22.6 | 0.88 | 26.9 [23.5, 30.7] | 39.1 | 0.67 |
| **Seçim yordamı** | **14.3 [12.6, 16.4]** | **19.7** | **0.91** | **26.6 [23.1, 30.5]** | **36.9** | **0.71** |

Raporlanacak tarafsız sayı son satırdır. Aile satırlarından en iyisini seçip onun skorunu vermek iyimser olur.

**Dış katlarda seçilenler.** Çekme: XGBoost 37, LightGBM 9, Random Forest 4. Akma: XGBoost 24, Random Forest 17, MLP 4,
LightGBM 3, Ridge 2.

**Tüm kayıtlarda seçilen (final aday).**

| Hedef | Model | Özellikler | Ayar | İç MAE |
|---|---|---|---|---|
| Çekme | XGBoost | Firma Ceq'i, kalite adı var | 176 ağaç, derinlik 4, öğrenme hızı 0.056 | 14.1 |
| Akma | Ridge | IIW Ceq, kalite adı var | alpha 6.4 | 25.9 |

**Seçim yordamına göre farklar** (20.000 tekrar, MAE, sipariş grupları): kalite ortalaması Çekme'de 5.1 [2.9, 7.6],
Akma'da 1.5 [0.1, 3.1] daha kötü; kimya gruplarıyla Akma farkı [−0.1, 4.0], yani sınırda. Akma'da hiçbir ayarlı aile
yordamdan ayırt edilemiyor.

## Beklentiler
1. Tuttu, hatta kazanç yok: ayarsız XGBoost Çekme'de 14.0, ayarsız Ridge Akma'da 26.3 idi (deney 0002).
2. Tuttu: Akma R² 0.71 ve RMSE 36.9 ile hedefi tutmuyor. Çekme tutuyor.
3. Tuttu: MLP Çekme'de geride, Akma'da ayırt edilemiyor.
4. Tuttu: Akma'da beş ayrı aile seçildi.

## Yorum
Ayarlama bu veride hatayı düşürmüyor. Hata, tekrar testlerinin gürültüsünden hâlâ büyük: RMSE / gürültü Çekme'de 2.26,
Akma'da 1.48. Eksik girdiler (çap, et kalınlığı, çift çekim) olası neden (INFERRED); ölçüm gürültüsü tek başına açıklamıyor. Akma'da Ridge'in seçilmesi
güçlü bir üstünlük değil: beş ayarlı ailenin iç MAE'si 25.9–26.3 (kalite ortalaması 28.6) ile neredeyse eşit.

**Düzeltme (2026-12-15, model denetimi).** Arama sayısı, `git_dirty` açıklaması ve gürültü yorumu düzeltildi; sayılar değişmedi.
Final seçim tek tohumla yapıldı; tohuma bağlılığı deney 0009 ölçer.
