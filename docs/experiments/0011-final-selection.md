# 0011: Final model seçimi

**Amaç.** Çekme ve Akma için birbirinden bağımsız, gerekçeli final seçim. Kullanıcı 2026-12-16'da kararı devretti; iki hedefte
aynı modeli kullanma zorunluluğu yok.
**Komut.** `python scripts/final_selection.py`

## Yöntem (sonuçlardan önce yazıldı ve commit edildi, 2026-12-16)
**Adaylar.** Ayarları baştan sabit: kalite ortalaması, Ridge, Random Forest, LightGBM, XGBoost (deney 0002 ayarları) ve Ridge ile
XGBoost'un eşit ağırlıklı ortalaması. Ortalama, biri yeni kimyada, öteki yeni siparişlerde iyi göründüğü için eklendi; ağırlık
aranmaz. Ayarlanmış modeller aday değil: olağan testte kazanç yok, yeni kimyada kayıp var (deney 0005, 0010).

**Üç test.** Tek tohuma veya tek bölünmeye bağlı kalmamak için:
- **A, yeni sipariş:** 5 katlı gruplu doğrulama, 20 yeni tohum (200–219).
- **B, görülmemiş döküm:** aynı, ama 41 kimya grubuyla, 20 yeni tohum.
- **C, zamanda ileri:** en yeni kayıtların yaklaşık %60'ı, %10'luk 6 ardışık blok. Her blok yalnız daha eski ve ilişkisiz
  siparişlerle eğitilen modelle tahmin edilir; 5 model tohumu. Deney 0006'daki tek bölünmenin yerine geçer.

**Seçim kuralı, her hedefte ayrı**
1. Her testte göreli hata = modelin MAE'si / o testteki en düşük MAE.
2. A'da göreli hatası 1.05'i aşan aday elenir (karar 0008'in eşdeğerlik eşiği).
3. Kalanlardan, üç testteki **en kötü** göreli hatası en düşük olan seçilir: hiçbir durumda fazla kaybettirmeyen model.
4. Daha sade bir aday bu değere 0.02 kadar yakınsa o seçilir. Sıra: kalite ortalaması, Ridge, Random Forest, LightGBM,
   XGBoost, ortalama.

**Güvenilirlik kontrolü.** Kural, kimya gruplarından 5.000 bootstrap örneğinde yinelenir. Seçilen model örneklerin yarısından
azında çıkıyorsa "modeller güvenilir biçimde ayırt edilemiyor" yazılır; seçim yine kuraldan gelir. RMSE de raporlanır.

**Bağımsız test değildir.** Aynı 833 kayıt önceki deneylerde de kullanıldı ve bu kural 0002–0010 görüldükten sonra yazıldı.
Raporlanan hatalar geliştirme ölçümüdür. Gerçek son sınama, firmadan gelecek yeni siparişlerdir.

## Beklenti
1. Çekme'de XGBoost seçilir. 2. Akma'da adaylar A'da %3 içindedir. 3. Akma'da Ridge B'de, ağaç modelleri C'de önde olur; kural
ortalamayı veya bir ağaç modelini seçer. 4. Akma'da güvenilirlik kontrolü %50'nin altında kalır.
