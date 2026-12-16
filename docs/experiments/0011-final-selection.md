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

## Sonuç
Commit `215905b`, bir kez çalıştırıldı. Zaman blokları: 332–653 eğitim, 68–97 test kaydı. MAE (MPa):

| Model | Çekme A / B / C | En kötü göreli | Akma A / B / C | En kötü göreli |
|---|---|---|---|---|
| Kalite ortalaması | 19.4 / 21.9 / 16.0 | 1.39 | 28.0 / 27.9 / 23.0 | 1.10 |
| Ridge | 16.4 / 24.9 / 15.8 | 1.29 | 26.3 / 27.8 / 23.8 | 1.07 |
| Random Forest | 14.9 / 20.0 / 15.7 | 1.09 | 26.2 / 30.3 / 22.3 | 1.09 |
| LightGBM | 14.5 / 22.9 / 14.7 | 1.19 | 26.7 / 31.7 / 23.0 | 1.14 |
| XGBoost | **14.0 / 19.3 / 14.6** | **1.01** | 26.1 / 30.7 / 22.8 | 1.10 |
| Ridge + XGBoost ortalaması | 14.4 / 21.0 / 14.5 | 1.09 | **25.4 / 28.4 / 22.1** | **1.02** |

**Seçim:** Çekme XGBoost, Akma ortalama. **Bootstrap payı:** Çekme XGBoost %67, ortalama %20, LightGBM %12.
Akma ortalama %57.5, Ridge %29, kalite ortalaması %13.

Akma RMSE'si de ortalamada en düşük (35.5 ve 31.3); görülmemiş dökümde Ridge ile aynı (37.3 ve 37.2).

## Beklentiler
1. Tuttu. 2. Kısmen: LightGBM %5, kalite ortalaması %10 geride. 3. Tuttu. 4. **Tutmadı:** pay %50'nin üstünde çıktı (%57.5).
