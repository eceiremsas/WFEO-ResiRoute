# G7: altı sel noktasının yeniden kontrolü (2026-12-11)

**Bu kontrolü bir yapay zekâ asistanı (Claude) yaptı, ekip üyesi değil.** Bu yüzden
`verified_by` ve ERRATA E6 değişmedi; E6 hâlâ "insan kontrolü bekleniyor" der. Bu dosya, insan
kontrolünü kısaltmak için hazırlandı: kontrol eden ekip üyesi her satırı kendisi açıp bakar, sağdaki
sütuna adını ve tarihi yazar. Altı satır imzalanınca E6 ve TECHNICAL_DESIGN (satır 581–582, 1095)
güncellenir. `flooded_points.geojson` değiştirilmez: SHA-256'sı ön kayıtta sabittir.

Yöntem: her arşiv kopyası (web.archive.org) tarayıcıda açıldı; SOURCES.md'deki alıntı sayfa
metninde aranıp bulundu; yayın zamanı sayfanın kendi `published_time` bilgisinden okundu; OSM yolları
OpenStreetMap API'sinden (`/api/0.6/way/<id>/full`) alınıp nokta ile en yakın düğüm arasındaki
mesafe ölçüldü.

| Nokta | Arşiv açılıyor | Alıntı sayfada | Tarih (pencere 13 Ekim 20:00Z – 15 Ekim 10:00Z) | OSM yolu ve uzaklık | Sonuç | İnsan kontrolü (ad, tarih) |
|---|---|---|---|---|---|---|
| IST01 Zincirlikuyu alt geçidi | Evet (AA, 20261015102339) | Evet, iki cümle de | AA yayın 14 Ekim 20:54 TRT; dosyada 20:45 TRT (17:45Z). 9 dk fark, ikisi de pencerede | 122154356 "Barbaros Kavşağı", trunk_link, tunnel=yes; 0 m | Uyuyor. Küçük not: yayın saati 20:54 | |
| IST02 İncirli Köprüsü altı | Evet (aynı AA sayfası) | Evet | 14 Ekim akşamı (AA); pencerede | 875501178 "İzzettin Çalışlar Caddesi", tunnel=yes, layer −1; 23 m | Uyuyor | |
| IST03 Mahmutbey Cad. / Selçuklu Bulvarı | Evet (Ensonhaber, 20261015055326) | Evet, iki cümle de | 14 Ekim 11:06 TRT (08:06Z); pencerede | 397789954 / 397789955 "Eski Edirne Asfaltı", layer 1 (üstteki köprü); 9 m / 11 m | Uyuyor; SOURCES'ta yazdığı gibi hangi alt geçit olduğu belirsiz | |
| IST04 Azerbaycan Caddesi | Evet (aynı AA sayfası) | Evet (AVM önü, araçlar suda) | 14 Ekim akşamı (AA); pencerede | 1194307731 "Azerbaycan Caddesi", primary; 10 m | Uyuyor | |
| IST05 Dereboyu Caddesi | Evet (Gazete Oksijen, 20261015092441) | Evet; "34 yaşındaki S.Y." de geçiyor; kaynakta cinsiyet yok | Zaman çizelgesi girdisi 01.52 (15 Ekim); pencerede | 537275456 / 231050511 "Dereboyu Caddesi"; 11 m / 5 m | Uyuyor; yaya olayı (ERRATA E5) | |
| IST07 Şile Otoyolu | Evet (Posta, 20261015104615) | Evet ("suda mahsur kaldı") | 14 Ekim 22:09 TRT (19:09Z); pencerede | 692815667 / 692815671 "Şile Otoyolu", trunk; 12 m / 91 m | Uyuyor | |

**Özet:** altı noktada da arşiv açılıyor, alıntı sayfada var, tarih pencerede ve OSM yolu
adıyla eşleşiyor. Tek fark IST01'in yayın saati (AA sayfası 20:54 TRT, dosyada 20:45 TRT). Her iki
saat de pencere içinde olduğu için dondurulmuş sonucu etkilemez. İnsan kontrolü bu farkı da
doğrularsa ERRATA'ya yazılmalı.
