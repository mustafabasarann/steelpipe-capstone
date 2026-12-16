# 0001: Veri kalitesi ve bölünmeler

**Tarih.** 2026-12-15. **Tür.** Veri kontrolü, model eğitimi yok.
**Veri.** SHA-256 `1e1bfddd…d5ae6ae`. **Komutlar.** `steelpipe data-check`, `steelpipe data-splits`.

## Veri (toplu)
| Ölçüm | Değer |
|---|---|
| Kayıt / sipariş / kalite | 833 / 142 / 25 |
| Grup (aynı sipariş veya aynı girdi) | 130, en büyüğü 52 kayıt |
| Tekrar girdi | 95 küme, 221 kayıt |
| Hata bayrağı (boş, sayı değil, pozitif değil, Akma ≥ Çekme) | 0 |
| Bilgi: aynı stok no | 4 kayıt |
| Bilgi: en az bir element sıfır | 36 kayıt |

Sayılar Phase 0'da ayrı bir script'le bulunanlarla aynı.

## Bölünmeler (`configs/splits_v1.json`)
| Şema | Bölünme | Test boyutu | Siparişi eğitimde olan test kaydı | Girdisi eğitimde olan | Kalitesi eğitimde olan |
|---|---|---|---|---|---|
| Gruplu 5 kat × 10 tekrar | 50 | 162–175 | %0.0 | %0.0 | %97.8 |
| Rastgele, seed 0–99 | 100 | 167 | %94.4 | %23.1 | %98.7 |

Gruplar katlara kalite dağılımı dengeli olacak biçimde atanır (karar 0001). Liste bir kez yazılır; kod üzerine yazmayı
reddeder ve yüklerken dosya hash'ini, veri hash'ini, grupları ve kat bütünlüğünü doğrular.

## Bağımsız denetim
Denetçi grupları kendi koduyla yeniden hesapladı: hiçbir katta bölünmüş sipariş veya girdi kümesi yok, 100 rastgele bölünme
`train_test_split` ile aynı. Kritik bulgu çıkmadı. Düzeltilenler: kat başına kalite dengesi, belirsizlik tanımı, çok büyük
sayılarda çöken okuyucu, dondurulmuş listenin hash ile korunması, sütun eşlemesi ve komut testleri.

**Yorum.** Gruplu şemada test kayıtlarının yaklaşık %2'si eğitimde hiç görülmemiş bir kaliteden gelir. Bu, gerçek
kullanımda da karşılaşılacak bir durumdur; sonuçlar raporlanırken ayrıca belirtilir.
