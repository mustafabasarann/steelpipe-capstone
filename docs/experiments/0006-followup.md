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
