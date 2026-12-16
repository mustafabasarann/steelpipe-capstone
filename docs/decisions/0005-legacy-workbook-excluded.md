# 0005: Eski 2405 satırlık dosya kullanılmaz

**Karar.** `BITIRME/steel-llm-project/data.xlsx` eğitimde veya testte, kullanıcı ve firma teyidi olmadan kullanılmaz.

**Neden (VERIFIED).** V ve Cu sütunları tüm satırlarda aynı, 0 < YS < UTS koşulunu sağlayan 1068 satırın 20'sinde fırın
sıcaklığı ve hızı sıfır, yeni dosyayla 19 ortak sipariş var. Bazı kalitelerde medyan Akma çok farklı (6050: 372'ye karşı
666; 1010: 259'a karşı 489 MPa). Bu, farklı ürün durumu veya dışa aktarım hatası olabilir.

**Onay gelirse.** Olası kullanım: ortak siparişler çıkarılarak ayrı bir dönem testi. Eğitime ekleme ayrı karar ister.
