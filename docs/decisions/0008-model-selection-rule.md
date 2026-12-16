# 0008: Model seçim kuralı ve bootstrap sayısı

**Durum.** Kabul, 2026-12-15. Kullanıcı teknik kararı devretti ("en doğru teknik kararı kendin ver"). Karar 0001'in yalnız
"Belirsizlik ve seçim kuralı" bölümünün yerine geçer. Bölünmeler, gruplar ve metrik hesabı değişmedi; deney 0002–0003
çıktıları olduğu gibi duruyor.

## Eski kuralın sorunu
Kural, farkı sıfırdan ayırt edilemeyen daha basit modeli seçiyordu. İki kusuru var:
1. **Kanıt yokluğunu eşitlik sayıyor.** Fark 3.9 MPa'ya kadar çıkabilecekken "fark yok" gibi davranıyordu.
2. **Keskin eşik.** Akma'da alt sınır −0.01 MPa. Kararın bu kadar ince bir çizgiye bağlanması, örnekleme sayısı ne olursa
   olsun savunulamaz.

## Bootstrap sayısı: 20.000
Önceden konan ölçüt: aralık sınırlarının rastgele oynaması (standart sapma), aralık genişliğinin %1'ini geçmesin.
`scripts/bootstrap_stability.py`, üç model çifti, MAE ve RMSE:

| Örnekleme | En büyük oynama / genişlik | Sonuç |
|---|---|---|
| 2.000 | %1.83 | Yetersiz |
| 20.000 | %0.63 | Yeterli |
| 200.000 | %0.23 | Gereksiz; sınırlar 0.02 MPa'dan az değişiyor |

`run_experiment` özetindeki tekil aralıklar 2000 ile kalır (yalnız betimleyici, yayımlanmış sonuç korunur).
Model farkları `steelpipe compare` ile 20.000 örneklemeyle verilir.

## Yeni kural
1. **Seçim ölçütü:** seçime ayrılmış verideki en düşük gruplu MAE. Bootstrap seçim yapmaz, yalnız belirsizliği gösterir.
2. **Sağlamlık kontrolü:** RMSE, R² ve kimya gruplarıyla temkinli aralıklar raporlanır. Seçimle çelişirlerse açıkça yazılır.
3. **Daha basit model** ancak eşdeğerliği gösterilirse tercih edilir: MAE farkının %95 üst sınırı, en iyi MAE'nin %5'inden küçük.
4. **Phase 4'te seçim yalnız iç katlarda.** Model ailesi, özellik seçeneği ve ayarlar iç katlarda belirlenir; dış katlar
   yalnız bu yordamın hatasını ölçer. Böylece dış katlar model seçmek için yeniden kullanılmaz.

## Geçici modeller
| Hedef | Seçim | Gerekçe |
|---|---|---|
| Çekme | **XGBoost** (LightGBM yerine) | Üç metrikte de en iyi. LightGBM'in üst sınırı %8; eşdeğerlik gösterilemedi |
| Akma | **Ridge** (değişmedi) | Üç metrikte de en iyi nokta değeri. Kalite ortalamasına göre RMSE 4.1 MPa [1.3, 7.0] daha iyi, temkinli gruplarda da [0.1, 9.2]. MAE farkı sınırda: 1.8 [−0.02, 3.9] |

%5 eşiği seçimi belirlemiyor: Çekme'de %8'e, Akma'da %14'e kadar her eşik aynı modelleri verir. Ridge'in ağaç modellerine
üstünlüğü gösterilmedi; onlarla eşit düzeyde, daha sade ve en düşük nokta hatasına sahip.

## Adillik ve sızıntı kontrolü
Altı model aynı veri, aynı özellikler ve aynı 50 bölünmede, birebir aynı test kayıtlarında ölçüldü (16.660'ar tahmin).
Hiçbiri ayarlanmadı. Bağımsız denetçi sızıntı bulmadı (deney 0002).

## Sınırlama
Kural, deney 0002 sonuçları görüldükten sonra değişti ve geçici seçim dış katlara bakılarak yapıldı. Bu nedenle 0002'deki en iyi
skorlar hafif iyimser olabilir. Seçim geçicidir; Phase 4 tarafsız ölçümü verecek. Hiç dokunulmamış bir test kümesi yok;
gerçek son sınama firmadan gelecek yeni veridir.
