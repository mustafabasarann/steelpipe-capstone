# 0002: Veri yerinde okunur, yalnız toplu çıktı

**Karar.** Excel projeye kopyalanmaz; git dışı `configs/data.local.toml` orijinal yolu gösterir ve dosya SHA-256 ile
doğrulanır. Komutlar, log'lar ve subagent promptları yalnız toplu istatistik içerir. Ham satır için önce kullanıcıya
sorulur. `tests/test_repository_privacy.py` yasak dosya türlerini ve kimlik biçimlerini arar; `.githooks/pre-commit` bu testi her commit'te çalıştırır.

**Neden.** T1'de firma verisinin GPT benzeri servislere doğrudan verilmemesi istendi. Kullanıcı ham satır görme izni
verdi; iki ifade arasında temkinli olan seçildi.

**Açık nokta.** Klasör OneDrive altında olduğu için veri ve arşiv zaten buluta eşitleniyor. Uygunluğuna kullanıcı karar verir.
