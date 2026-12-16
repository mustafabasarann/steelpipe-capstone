# 0004: LLM yalnız açıklar

**Karar.** NLP bileşeni hesaplanmış bilgiyi Türkçe cümleye döker. Deterministik şablon her zaman çalışır; yerel Ollama
(`qwen2.5:7b`, yoksa `3b`) isteğe bağlı katmandır. Çıktıdaki her sayı girdi bilgilerinde yoksa metin reddedilir ve şablon kullanılır.

**Neden.** Konu tanımı NLP bileşeni istiyor; danışman küçük ve yerel bir çözümün yettiğini, RAG gerekmediğini söyledi.

**Güncelleme (2026-12-15).** Yapay verilerle 9 reçetede denendi. 3B modeli üç kez metni aynen kopyaladı; 7B daha akıcı
yazdı, iki bozuk yanıtını denetim reddetti. Denetim artık sayı dışında şunlara da bakar: Çekme ve Akma yer değiştirmiş mi,
bir etki başka girdiye veya işarete bağlanmış mı, uyarı gizlenmiş mi, artış/azalış yorumu veya garanti ifadesi eklenmiş mi.
Anlam hatası yine de kalabilir; bu yüzden şablon metin hep üstte görünür ve esas olan odur.

**Güncelleme (2026-12-16).** LLM'e ikinci bir görev verildi: yeni bir tabloda kuralların tanımadığı sütun başlıklarına alan
önermek. Modele yalnız başlık ve değer aralığı gider, hücre gitmez. Öneri önce değer aralığıyla denetlenir, sonra **kullanıcı
onaylamadan kullanılmaz**. Okuma, birim dönüşümü, sayısal karşılaştırma ve uygunluk sınıfı deterministik Python'dur. Özet yeniden
yazılırken uygunluk sonucu aynen geçmezse yanıt reddedilir. Doğruluk ölçümü: deney 0014.
