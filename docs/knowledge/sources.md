# Kaynak envanteri

Yollar: `A/` = `_reference_archive/SteelPipe_ClaudeCode_KaynakPaketi/`, `CODEX/` = masaüstü `SteelPipe-Capstone/`,
`BITIRME/` = masaüstü `Bitirme/`. Hepsi salt okunur.

| Yer | İçerik | Güven |
|---|---|---|
| `A/00_BASLA_BURADAN` | Devir belgesi ve açıklamalar | İkincil, çoğu doğrulandı |
| `A/01_Toplantilar_Orijinal` | 9 otomatik transkript (T1–T9) | Konuşmacı ayrımı belirsiz |
| `A/02_Resmi_Kaynaklar` | Ders planı, konu listesi, ilk sunum, firma 1505 sunumu, şablon | Birincil |
| `A/04_Deneyler_100_Run` | 100 tekrarlı deneyin script'i ve CSV'leri | Birincil |
| `A/05_Grade_Analizi` | Kalite bazlı sonuçlar | Birincil |
| `A/06_Dis_Veri_Denetimleri` | Dış veri denetimi, phase 1 ve 2a | Birincil |
| `A/07_Raporlar_ve_Gelisim` | Literatür notu, firma PDF'leri, durum raporu, konuşma metni | Karışık; literatür zayıf |
| `A/08_Sunum_Taslaklari` | Taslaklar; "NOT_FOR_SUBMISSION" dosyası kanıt değildir | Kullanılmaz |
| `CODEX/docs/audit`, `docs/baseline` | 12 denetim, Phase 1.1 ve 1.2 raporları | Birincil (yöntem) |
| `CODEX/src/steelpipe_baseline` | Önceki altyapı kodu, 28 test fonksiyonu | Tasarım referansı, kopyalanmaz |
| `BITIRME/SteelPipe-DataIntegration` | Güncel firma Excel'i, phase1/2a/2b | Veri kaynağı |
| `BITIRME/steel-llm-project` | Eski 2405 satırlık `data.xlsx` | Onaysız kullanılmaz (karar 0005) |
| `BITIRME/steelbench_core_open.csv` | Halka açık SteelBench v1.0, 1.360 satır | `external_datasets.md` |
| `data/external/` (git dışı) | Deney 0015'in iki açık dosyası, hash'leri `src/steelpipe/external.py` içinde | Birincil |

Dış veri setlerinin tamamı ve sınıfları: `external_datasets.md`.

## Güncel firma dosyası
`BITIRME/SteelPipe-DataIntegration/data/company/1505_Raporu.xlsx`
SHA-256 `1e1bfddd7515f1be6546ebde0205d17935c374f4f9c71f76833081f39d5ae6ae`

## Arşiv bütünlüğü (VERIFIED, 2026-12-15)
37 kayıtlı hash'ten 32'si eşleşti. 3 toplantı dosyası yeniden adlandırılmış, içerik aynı. 2 açıklama dosyası
belgelenmiş v2 güncellemesiyle değişmiş.

## İncelenmeyenler
"Final_Example" sunumu, `BITIRME/gpt` PDF'leri, PNG'ler. Phase 2b raporunun yalnız baş kısmı okundu.
Masaüstündeki `toplantı.txt` proje terimlerini içermiyor; ilgisiz sayıldı ve okunmadı.
