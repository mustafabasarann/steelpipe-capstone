# 0001: Ana ölçüt gruplu çapraz doğrulama

**Durum.** Kabul. **Protokol 2026-12-15'te, karşılaştırmalı model sonuçları görülmeden donduruldu.** Liste
`configs/splits_v1.json`, SHA-256'sı `evaluation/splits.py` içinde. Protokol onaylanan planın parçasıdır; bundan sonra
değiştirmek kullanıcı onayı ve yeni karar kaydı ister.

**Bölünme.** Aynı siparişi veya aynı model girdilerini paylaşan satırlar tek gruptur (bağlantılı bileşen, 130 grup,
en büyüğü 52 satır). Ana ölçüm 5 kat × 10 tekrar; gruplar katlara kalite dağılımı benzer kalacak biçimde dağıtılır
(`StratifiedGroupKFold`). Ayar seçimi yalnız iç katlarda, aynı yöntemle. Rastgele 80/20 (seed 0–99) yalnız geçmişle
karşılaştırma için.

**Neden gruplu.** Tarihsel rastgele bölünmelerde test satırlarının ortalama %94.4'ünün siparişi, %23.1'inin birebir
girdisi eğitimde de vardı. O skorlar yeni siparişe genellemeyi göstermez.

**Neden kalite dengeli.** İlk taslak yalnız kat boyutunu dengeliyordu; en büyük kalitenin payı katlarda %10–74 arasında
oynuyor, bazı katlarda bir ana kalite hiç bulunmuyordu. Dengeli sürümde pay %34–37, her katta her ana kaliteden en az 12
satır var. Grup tanımı değişmedi. Değişikliği bağımsız denetçi önerdi; denetçi bunu tek bir Random Forest ile göstermişti.

**Metriklerin hesabı.** Her tekrarda 5 katın tahminleri birleştirilir, metrik 833 satır üzerinden bir kez hesaplanır,
sonra 10 tekrarın ortalaması alınır. Kat bazında R² ortalaması ana sonuç olarak kullanılmaz.
Metrikler: MAE, RMSE, R², gürültü tabanına oran, ±1 tekrar standart sapması içindeki tahmin oranı, kalite bazında hata ve n,
aralık kapsaması ve genişliği.

**Belirsizlik ve seçim kuralı.** *(Bu bölüm 2026-12-15'te karar 0008 ile değiştirildi; aşağıdaki ilk hali kayıt için duruyor.)*
Tekrarlar aynı veriyi kullandığından tekrarlar arası sapma belirsizliği olduğundan küçük
gösterir. Bu yüzden iki modelin MAE farkı **gruplar üzerinden eşleştirilmiş bootstrap** ile (2000 örnekleme, %95 aralık)
değerlendirilir. Aday, en düşük MAE'li modeldir. Farkı sıfırdan ayırt edilemeyen daha basit bir model varsa o tercih
edilir. Sadelik sırası: kalite ortalaması, Ridge, Random Forest, LightGBM, XGBoost, MLP. Son karar kullanıcınındır.

**Kalite bazında iddia.** Yalnız 65 ve üzeri kaydı olan 6 kalite için yapılır. 12 kalite tek gruptan oluşur; testte her
zaman "eğitimde hiç görülmemiş kalite" durumundadır.

**Bilinen sınırlamalar.** Gruplu test kayıtlarının yaklaşık yarısı, eğitimde aynı kaliteden ve aynı kimyadan bir kayda sahip
(denetçi ölçümü: %53). Muhtemel neden aynı dökümün birden çok siparişte kullanılması. Bunlar da birleştirilirse 41 grup
kalır ve en büyüğü 288 satır olur; bu yüzden birleştirilmedi, duyarlılık analiziyle raporlanacak. Zamana göre ayrılmış
ikincil test de planlandı.

**Sonuç.** Sunumdaki eşikler (R² ≥ 0.85, RMSE ≤ 30) değiştirilmez; tutsa da tutmasa da raporlanır.
