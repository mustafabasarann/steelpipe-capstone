# Dış veri setleri (tarama ve uyumluluk, 2026-12-16)

**Sonuç.** Soğuk çekilmiş boruda kimya, alan küçülmesi, fırın sıcaklığı/hızı ve Çekme/Akma'yı birlikte veren açık bir veri seti
bulunamadı. "Doğrudan" veya "dönüşümle" kullanılabilir sınıfına giren set yok. En yararlı kaynak, kendi derlediğimiz küçük
yayın tablosudur. Arama kanıtı "bulunmadı" demektir, "yoktur" demek değildir.

**Nasıl bakıldı.** Üç araştırma ajanı Kaggle, Mendeley, Zenodo, Figshare, Dataverse, Dryad, OSF, 4TU, OpenML, UCI, GitHub, Materials
Project, NIMS, MatWeb ve makale eklerini taradı (REPORTED). Aşağıda VERIFIED yazan satırlarda dosyayı veya makale sayfasını ana
ajan açıp saydı. Firma verisi hiçbir yere gönderilmedi.

**Sınıflar:** 1 doğrudan · 2 dönüşüm ve doğrulama sonrası · 3 transfer/ön eğitim araştırılabilir · 4 yalnız karşılaştırma · 5 uygun değil

| Set | Gerçek içerik | Lisans | Eksik veya uyumsuz | Sınıf |
|---|---|---|---|---|
| **Yayın tablosu: çekilmiş borular** (aşağıda) | 6 çelik, 48 test; 4 çeliğin kimyası var (32 test). VERIFIED | Makalelerde CC ifadesi bulunmadı; yalnız sayısal bulgular, kaynakla | Fırın hızı yok, kimya sayısı çok az, 38'i grafikten okundu (±10 MPa) | **3** |
| Mendeley jmwb9ddd43 (Birbilis) | 3.234 satır, 1.541'i tekrar, 329 farklı reçete; düşük alaşım penceresi 314 satır. VERIFIED | CC BY 4.0 | Boru 0, deformasyon ve fırın yok; penceredeki 314 satırın 77'si tekrar; pencerenin Çekme ortancası 435 MPa (firma 620) | **3**, zayıf |
| Zenodo 19000367 (Cleveland) | 182 sökülmüş yapı elemanı, 175'inde tam kimya. VERIFIED | CC BY 4.0 | Sıcak haddelenmiş profil (8'i kutu profil), proses yok; Ceq–Akma ilişkisi 0.04 | **3**, zayıf |
| Zenodo 24231683 (Taniushkina) | 7.341 durum, 945 makale. Oda sıcaklığı, düşük alaşım, ana metal: 207 durum, 52 makale; soğuk çekilmiş 5, boru 0. VERIFIED | CC BY 4.0 | Yarısı su verilmiş; benzer ürün 5 satır | **4** |
| SteelBench v1.0 (Zenodo 18530558) | 1.360 satır. VERIFIED. 753'ü şartname alt sınırı (REPORTED) | CC BY yazıyor, NIMS koşullarıyla çelişkili (REPORTED) | Ölçüm ile alt sınır karışık | **4** |
| Zenodo 17704410 / 18259932 (Jalalian) | 538 kalite. VERIFIED (ilki) | CC BY yazıyor, kaynağı MatWeb vb. | Katalog aralığı, ölçüm değil | **5** |
| Mendeley msf6jzm52g (Yu) | Endüstriyel sıcak hadde, sütunları belgesiz | CC BY 4.0 | İndirme bot doğrulamasına takıldı, **dosya görülmedi**. Elle indirilebilir | Bilinmiyor |
| NIMS MatNavi (düşük alaşım, STB410 boru) | 915 satır / 7 döküm (REPORTED) | Yeniden dağıtım yasak, kayıt gerekir | Durum farklı | **4** |
| SteelProBench (Kaggle) | 12.308 satır, LLM ile çıkarılmış (REPORTED) | CC0 iddiası doğrulanmadı | Oturum gerekir, kökeni zayıf | **4** |
| Sudan ve Pakistan nervürlü çelik | 12.161 ve 565 test (REPORTED) | CC BY 4.0 | Kimya yok | **4** |
| Figshare 7250453, matbench, Citrine | 312 yüksek alaşım (REPORTED) | MIT | Başka çelik sınıfı | **5** |
| MatWeb, MakeItFrom, Total Materia | Katalog | Toplu alma ve ML kullanımı yasak (REPORTED) | | **5** |

## Çekilmiş boru tablosu (`configs/external/drawn_tubes.toml`)
Andrade ve Al-Qureshi 2009 (SAE 1012, ST-52), Giorgini 2013 (SAE 1010, St 52; kimyası yok), Ridzoň ve ark. 2009/2010/2019 (E355, E235).
Hepsi normalize veya sıcak haddelenmiş borudan **soğuk çekilmiş, sonrasında ısıl işlem görmemiş** (+C) malzemedir. Değerleri ana
ajan makale sayfalarındaki şekil ve tablolarla karşılaştırdı.

Uydurulan yasa (çelikler eşit ağırlıklı): `dayanım = a + b·Ceq(IIW) + k·ln(Sç.Def)^n`

| | a | b | k | n | Kendi verisinde RMSE | Bir çelik dışarıda bırakılınca sapma |
|---|---|---|---|---|---|---|
| Çekme | 182 | 901 | 340 | 0.56 | 52 | −158 … +127 |
| Akma | 102 | 744 | 453 | 0.51 | 65 | −144 … +154 |

Son sütun önemli: yasa dört çeliğe dayanıyor ve **tek başına güvenilir değildir**.

### Firma verisine ne söylüyor?
Firma kaydı hiç kullanılmadan kurulan yasa, 833 kayıtta Çekme'yi 22.5, Akma'yı 28.1 MPa MAE ile veriyor (deney 0015,
`tube_law_alone`). Ortalama sapma Çekme'de +13.4, Akma'da +7.7 MPa, yani yasa biraz yüksek tahmin ediyor. Yorum (INFERRED):
- Sç.Def'in kesit oranı olduğu varsayımıyla ve **fırın son çekmeden önce** sırasıyla uyumludur. Altı yayın çeliğinde Akma/Çekme
  oranı normalize halde 0.65–0.72, sıcak haddede 0.75, çekilmiş halde 0.78–0.98; firmada ortanca 0.94. Açık soru 15 için dış kanıttır, kanıtlamaz.
- Firmanın dayanım düzeyi yayımlanmış ürünlerle aynı bölgededir; birim veya ölçek hatası belirtisi yoktur.

## Neden doğrudan birleştirilmiyor?
1. Dış setlerin hiçbirinde fırın sıcaklığı, hızı, makine ve Sç.Def birlikte yok; firma modelinin girdileri boş kalır.
2. Aynı kimyada son durum (sıcak hadde, normalize, çekilmiş) dayanımı 200–300 MPa değiştirir. Durum bilinmeden eklenen satır, modele
   yanlış kimya etkisi öğretir.
3. Katalog satırları tek ölçüm değildir; tekrarlar ve tipik değerler içerir.

Denenen kullanım yolları ve sonuçları: `docs/experiments/0015-external-data.md`.

## En umut verici ek veri dışarıda değil
Firmanın eski 2.405 satırlık dosyası (`data.xlsx`) aynı ürün ve aynı fabrikadandır. V ve Cu sütunları aynı, bazı kalitelerde Akma düzeyi
güncel veriden çok farklı. Karar 0005 gereği kullanıcı ve firma onayı olmadan kullanılmaz; önce bu iki sorun açıklanmalıdır.
