# 0004: LLM yalnız açıklar

**Karar.** NLP bileşeni hesaplanmış bilgiyi Türkçe cümleye döker. Deterministik şablon her zaman çalışır; yerel Ollama
(`qwen2.5:3b`) isteğe bağlı katmandır. Çıktıdaki her sayı girdi bilgilerinde yoksa metin reddedilir ve şablon kullanılır.

**Neden.** Konu tanımı NLP bileşeni istiyor; danışman küçük ve yerel bir çözümün yettiğini, RAG gerekmediğini söyledi.
