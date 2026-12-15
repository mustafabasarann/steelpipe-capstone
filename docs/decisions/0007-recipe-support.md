# 0007: Ters arama gözlenmiş destekle sınırlı

**Karar.** Kalite ve kimya sabitken yalnız sıcaklık, hız, deformasyon ve makine seçenekleri taranır. Adaylar aynı
kalitede gözlenmiş kayıtlara yakın olmak zorundadır. Her öneride benzer kayıt sayısı, tahmin aralığı ve "geçmişte
gözlenmiş, onaylı üretim sınırı değildir" etiketi gösterilir. Çözüm yoksa açıkça söylenir.

**Neden.** Onaylı üretim sınırı yok. Ağaç modelleri veri dışında güvenilir tahmin vermez. Maliyet verisi olmadığından
"daha ekonomik" önerisi yapılmaz; NSGA-II ancak ölçülmüş ve çelişen hedefler gelirse düşünülür.

**Uygulama (2026-12-15, üretim denetiminden sonra).** Ara değer taranmaz; adaylar o kalitede birlikte kaydedilmiş tam
ayarlardır. Sıra: önce durum (hata payıyla birlikte hedefte, yalnız tahmin hedefte, hedef dışı), sonra ayarın kaç siparişte
kullanıldığı. Yalnız paya göre sıralansaydı "en az" hedefinde hep en çok deforme edilen boru öne çıkardı. Girilen kimyaya
aynı kalitede yakın kayıt yoksa ayar "Benzer kayıt yok" durumuyla sona gider.
