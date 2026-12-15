# 0001: Ana ölçüt gruplu çapraz doğrulama

**Karar.** Aynı siparişi veya aynı model girdilerini paylaşan satırlar tek gruptur (bağlantılı bileşen, 130 grup,
en büyüğü 52 satır). Ana ölçüm 5 katlı gruplu doğrulama, 10 tekrar. Ayar seçimi yalnız iç katlarda. Rastgele 80/20
(seed 0–99) yalnız geçmişle karşılaştırma için.

**Neden.** Tarihsel rastgele bölünmelerde test satırlarının ortalama %94.4'ünün siparişi, %23.1'inin birebir girdisi
eğitimde de vardı. O skorlar yeni siparişe genellemeyi göstermez.

**Metrikler.** MAE, RMSE, R², gürültü tabanına oran, ±1 tekrar standart sapması içindeki tahmin oranı, kalite bazında
hata ve n, aralık kapsaması ve genişliği. Seçim gruplu MAE ile; farklar belirsizlik içindeyse basit model.

**Sonuç.** Skorlar muhtemelen tarihselden düşük çıkar. Sunumdaki eşikler (R² ≥ 0.85, RMSE ≤ 30) değiştirilmez.
