# Bekleyen girdiler (ekipten gelecek bilgiler)

**Durum: 2026-12-11 (gece kontrolü).** Teslim: **12 Aralık 2026, 23:59 UTC** (iç hedef: 11 Aralık 21:00 UTC).

Bu dosya, kodla ya da belgelerle çözülemeyen, yalnızca ekibin verebileceği bilgileri listeler.
Her madde için: ne gerekiyor, nereye yazılacak, kim sorumlu. Bir madde tamamlanınca kutuyu
işaretleyin (☐ → ☑) ve ilgili dosyadaki `[TO BE FILLED…]` metnini gerçek bilgiyle değiştirin.
Kural: yalnızca **doğru ve doğrulanabilir** bilgi yazılır (yarışma kuralı; TECHNICAL_DESIGN §10).

Son kontrol: teslimden önce şu komut hiçbir sonuç döndürmemeli:

```
git grep -n "TO BE FILLED" -- docs README.md
```

| # | Gereken bilgi | Nereye yazılacak | Sorumlu | Durum |
|---|---|---|---|---|
| G1 | **Ekip üyeleri ve rolleri** (ad soyad, projedeki rolü) | `TECHNICAL_DESIGN.md` satır 7, `FEASIBILITY.md` satır 7, `JURY_BRIEF.md` satır 4 | Ekip lideri | ☐ |
| G2 | **Ekip lideri** (ad soyad) | `TECHNICAL_DESIGN.md` satır 8, `FEASIBILITY.md` satır 8 | Ekip lideri | ☐ |
| G3 | **Bölümler, üniversiteler ve ülkeler** | `TECHNICAL_DESIGN.md` satır 9, `JURY_BRIEF.md` satır 4 | Ekip lideri | ☐ |
| G4 | **Videodaki müziğin adı, lisansı ve bağlantısı** (telifsiz ya da lisanslı olmalı) | `CHECKLIST.md` C7 | Video sorumlusu | ☐ |
| G5 | **Zealous teslim formu**: video biçimi/boyutu, yazılı teslimin sayfa/kelime sınırı, takım fotoğrafı özellikleri, ek alanlar (özet, ülke, üniversite). Sayfa yalnızca giriş yapınca görünüyor | `CHECKLIST.md` U1, U3, U4, U8 (*TBC (Zealous)* yazan hücreler) | Teslim sorumlusu | ☐ |
| G6 | **150 kelimelik özet** (form istiyorsa) | Zealous formu; taslağı `JURY_BRIEF.md` girişinden çıkarılabilir | Teslim sorumlusu **2026-12-11: 150 kelimelik taslak `ABSTRACT.md` içinde; formun sınırına göre kısaltın.** | ☐ taslak hazır |
| G7 | **6 sel noktasının insan kontrolü**: bir ekip üyesi her noktayı arşivlenmiş kaynakla ve OSM ile karşılaştırmalı. Şu an kontrolü yalnızca yapay zekâ yapmış görünüyor (ERRATA E6) | `src/resiroute/data/istanbul/flooded_points.geojson` içindeki `verified_by` alanları; `TECHNICAL_DESIGN.md` satır 581–582 ve 1095; `ERRATA.md` E6 durumu. **Not:** dosyanın SHA-256'sı ön kayıtta (`preregistration.json`, `inputs_sha256`) sabit; dosya değişirse doğrulama çalışmaz. Kontrol sonucu dosyaya değil ERRATA E6'ya ve TECHNICAL_DESIGN'a yazılmalı | Bir ekip üyesi (kendi adıyla) | ☐ |
| G8 | **IST05 kaynağı**: Dereboyu Caddesi'nde ölen kişinin yaşı ve cinsiyeti. Gazete Oksijen yalnızca "S.Y." diyor; belgelerde şimdilik "34 yaşında yaya" yazıyor. Cinsiyet ya da yaşı belirten arşivlenmiş bir kaynak varsa eklenmeli, yoksa "yaya" kalmalı; yaş da kaynakla doğrulanmalı | `TECHNICAL_DESIGN.md` satır 28 ve 127, `JURY_BRIEF.md` satır 15, `ERRATA.md` E5, `data/istanbul/SOURCES.md` IST05 | Bir ekip üyesi **2026-12-11: Yaş (34) üç kaynakta doğrulandı (Gazete Oksijen, Posta/DHA, Evrensel 18 Ekim). Hiçbir kaynak cinsiyeti açıkça yazmıyor; "yaya" kalıyor, ad yazılmıyor (ERRATA E5).** | ☑ |
| G9 | **Takım fotoğrafı**: herkesin görünür olduğu bir JPG ve herkesin WFEO'nun fotoğrafı kullanmasına onayı | Zealous formu; `CHECKLIST.md` U3 | Ekip lideri | ☐ |
| G10 | **Video kaydı ve yükleme**: `VIDEO_SCRIPT.md` v1.3 sürümüyle kaydedilecek, İngilizce altyazı videoya gömülecek (`video_subtitles_en.srt`) | `CHECKLIST.md` U1 | Video sorumlusu | ☐ |
| G11 | **PR #10'un main'e alınması** ve ardından `develop`'un main ile eşitlenmesi | GitHub | Repo sahibi **2026-12-11: PR #10 main'e alındı. `develop` main'in 7 commit gerisinde; repo sahibi eşitlemeli.** | ☑ |

## Notlar

- **2026-12-11 kaynak kontrolü (ERRATA E14):** belgeler "iki kişi öldü, ikisi de yaya" diyordu;
  bu yalnızca 14 Ekim gecesi için doğru. Valilik 19 Ekim'de İstanbul'da **6 ölüm** açıkladı.
  README, TECHNICAL_DESIGN, JURY_BRIEF, CRITERIA_MAP, FEASIBILITY ve video 2. replik
  ("Six people died.") düzeltildi. **Video bu satırla kaydedildiyse 2. replik yeniden
  seslendirilmeli ya da altyazı düzeltilmeli.** E14'teki dört kaynaktan üçünün arşivi var
  (ERRATA E14). **Kalan tek iş:** Gazete Oksijen 19 Ekim sayfasını
  <https://web.archive.org/save/https://gazeteoksijen.com/turkiye/istanbuldaki-sel-felaketinde-olenlerin-sayisi-6ya-yukseldi-293094>
  adresinden kaydedip arşiv bağlantısını ERRATA E14'e ekleyin.
- **PR #11 ve #12 main'e alındı, `develop` main ile eşitlendi (G11 tamam).** Dal koruması
  (issue #7) yönetici yetkisi ister; repo sahibi açmalı.
- **Canlı veri (PR #12):** İstanbul sekmesinde isteğe bağlı ECMWF yağış tahmini. İBB açık
  verisi CORS yüzünden tarayıcıdan okunamıyor; Open-Meteo kullanıldı.
- C11 (kur): ECB 10 Aralık 55,4666 (+%0,06), maliyetler değişmiyor.

- Sürüm 1.3.0'daki düzeltmeler PR #10'dadır. Dondurulmuş v1.2.0 İstanbul sonucu değişmez.
- Canlı demo: <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en>. Sayfa, main'deki CI başarılı
  olduktan sonra güncellenir.
- Belgeler İngilizcedir; bu liste ekip içi kullanım içindir ve teslim PDF'ine girmez.
