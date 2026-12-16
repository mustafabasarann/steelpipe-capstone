# 0014: Yerel model sütun başlıklarını doğru tanıyor mu?

**Amaç.** "Yeni veri seti" ekranında LLM önerisinin doğruluğunu ve yerel modellerin durumunu ölçmek.
**Komut.** `python scripts/column_mapping_check.py` (Ollama açıkken). Firma verisi kullanılmaz; başlıklar uydurmadır.

## Yerel LLM durumu (2026-12-16)
Ollama 0.40.13 kurulu, denetim başladığında sunucu kapalıydı. İki model gerçekten yüklü ve çalışıyor (VERIFIED).
Tablodaki süre ve sayılar oturumda ölçüldü, deney kaydı dosyası yok (REPORTED):

| Model | Disk | Yorum süresi (6 demo reçetesi) | Denetimi geçen | Not |
|---|---|---|---|---|
| `qwen2.5:7b` (Q4_K_M) | 4.36 GB | 8–9 sn, ilk yanıt 23–27 sn | 5/6 | Varsayılan |
| `qwen2.5:3b` | 1.8 GB | 2.5 sn | 5/6 | 6 yanıtın 2'si metnin kopyası |

**Çevrimdışı çalışma.** Varsayılan ayarda Ollama sunucusu açılışta ollama.com'a bağlantı kurdu (kendi bulut özelliği). Reçete gönderildiğine
dair iz yok, içerik incelenmedi. `OLLAMA_NO_CLOUD=1` ve ölü vekil sunucu ile iki model de aynı çalıştı, dış bağlantı görülmedi.

## Sütun eşleme
İlk denemedeki hatalar (3B: 13 yanlış) kurallarla azaltıldı: uzama, kükürt gibi bilinen başka özellikler modele hiç sorulmuyor,
makine adı sayısal olamıyor. Bu yüzden ikinci ölçüm, kurallar yazıldıktan sonra hazırlanan ayrı başlıklarla yapıldı.

| | Geliştirme, 29 sütun: doğru / yanlış | **Ayrılmış, 30 sütun: doğru / yanlış** |
|---|---|---|
| Yalnız kurallar | 7 / 0 | **1 / 0** |
| Kurallar + 7B | 25 / 1 | **27 / 1** |
| Kurallar + 3B | 28 / 1 | **26 / 3** |

Örnek hata: 7B, Fransızca "Coulée" (döküm no) sütununu fırın sandı.

**Yorum.** LLM burada gerçekten iş yapıyor: kurallar yabancı başlıkların çoğunu tanımıyor, model tanıyor. Ama hata yaptığı için
öneriler "doğrulayın" diye işaretlenir ve kullanıcı onaylamadan hesap yapılmaz.
**Birimler.** Doğru alan doğru değer demek değildir: alan küçülmesi (%) ve gerinim, firmanın alan oranına çevrilir. Denetimden önce bu
dönüşüm eksikti; düzeltildi ve teste bağlandı.
**Sınırlar.** Başlıkları ana ajan yazdı, örnek küçük. Kayıtta commit ve Ollama sürümü yok. Özeti yeniden yazarken 3B bir kez kaynakta olmayan cümle ekledi ("Diğer kimyasal
katkılar yok"); sayısal denetim bunu yakalamaz. Esas metin bu yüzden hep şablondur.
