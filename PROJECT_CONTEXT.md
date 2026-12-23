# MXIK ariza — loyiha konteksti

Bu fayl loyihaning yagona haqiqat manbai. Claude ham, boshqa yordamchi ham ishni shundan boshlaydi
va har qarordan keyin uni yangilaydi.

## Maqsad

«Свод кодов» jadvalidagi MXIK kodi yo'q dorilar uchun tasnif.soliq.uz saytiga yangi kod arizasini
tayyorlash, yuborishga olib kelish va berilgan kodni ko'rsatish. Egasi: Eldor Erkinov (BAYAN MEDICAL),
dasturchi emas.

## Buzilmaydigan qoidalar

1. Dastur captchani o'qimaydi va yozmaydi, «Отправить»ni bosmaydi. Buni foydalanuvchi qiladi.
2. Dastur E-IMZO kaliti va paroliga tegmaydi, parol saqlamaydi.
3. Google jadval faqat o'qiladi. Dastur unga hech narsa yozmaydi; olingan kodni foydalanuvchi o'zi kiritadi.
4. Bitta shtrix-kodga ikki marta ariza ketmasligi kerak (jurnal + saytdagi kod tekshiruvi).
5. Dastur nomni o'zi tuzatmaydi. Brend yoki qadoq soni katalogdan farq qilsa, qator to'xtatiladi. Faqat dori shakli
   yozuvi farq qilsa (odatda imlo), qator «ogohlantirish» bo'ladi: foydalanuvchi o'zi belgilasa, ariza jadvaldagi
   nom bilan o'zgarishsiz yuboriladi. Dastur bunday qatorni o'zi belgilamaydi.
6. Sayt himoyasini (captcha, bot tekshiruvi) chetlab o'tadigan hech narsa qo'shilmaydi.
7. Ombor ochiq (public). Unda faqat test ma'lumot bo'ladi: haqiqiy jadval va uning ID'si, RU fayllari, ichki papka
   yo'llari, telefon raqami va sozlamalar repoga qo'yilmaydi. Ular faqat foydalanuvchi kompyuteridagi sozlamada turadi.

## Qarorlar

| Sana | Qaror | Kim |
| --- | --- | --- |
| 2026-12-06 | Kompyuterga o'rnatiladigan alohida dastur (setup bilan) | Eldor |
| 2026-12-06 | Nomlar mxik bayan katalogi (`catalog.json`) bilan shtrix-kod bo'yicha solishtiriladi | Eldor |
| 2026-12-06 | Jadval Google'da qoladi, dastur undan ro'yxat oladi; foydalanuvchi qatorni belgilab «Ariza berish»ni bosadi | Eldor |
| 2026-12-06 | Jadvalga dastur yozmaydi | Eldor |
| 2026-12-06 | RU fayli sozlamadagi papkadan, `<N>. <Brend>\…РУ….pdf` ko'rinishida, brend bo'yicha topiladi | Eldor / Claude |
| 2026-12-06 | RU betlari bitta rasmga birlashtiriladi: sayt arizaga faqat birinchi faylni qo'shadi va 2 MB dan katta faylni olmaydi | Claude |
| 2026-12-06 | Python + Playwright, kompyuterdagi Edge (yo'q bo'lsa Chrome), boshqaruv paneli brauzer ichida | Claude |
| 2026-12-06 | Jadval dasturning brauzeridagi Google kirishi orqali o'qiladi; zaxira yo'l: yuklab olingan CSV | Claude |
| 2026-12-06 | Interfeys ikki tilda: rus (standart) va o'zbek, panelda almashtirish tugmasi. Xabarlar `i18n.py` da | Eldor |
| 2026-12-06 | Dori shakli yozuvidagi farq to'xtatmaydi, ogohlantiradi; foydalanuvchi belgilab yuborishi mumkin | Eldor |
| 2026-12-06 | Google dastur brauzerida kirishga ruxsat bermadi: jadval hozircha yuklab olingan CSV orqali o'qiladi | sinovda aniqlandi |
| 2026-12-06 | Boshqaruv oynasi dastur ko'rinishida (varaq va manzil satrisiz) ochiladi; sayt yonida oddiy brauzer oynasida | Eldor |
| 2026-12-06 | Dizayn BAYAN MEDICAL uslubida: bayan-mxik saytining ranglari (#281274, #0a8ee0), Inter shrifti, kompaniya belgisi | Eldor |
| 2026-12-09 | Katalog ikki qismdan o'qiladi: `catalog.json` va saytning admin panelidan qo'shilgan kodlar (`settings/catalog`, ochiq o'qiladi). Telegram bot ham shunday qiladi | xato tuzatildi: yangi 3 kod «katalogda yo'q» chiqqan |
| 2026-12-10 | Ombor ochiq qilinadi (yopiq omborda GitHub yig'ishni to'lov sababi bilan rad etdi); jadval ID'si va papka yo'li koddan olib tashlandi | Eldor |
| 2026-12-16 | Asosiy ro'yxat manbai — mxik bayan saytining Asl Belgisi ro'yxati («Свод кодов» ham shundan to'ldiriladi). Foydalanuvchining saytdagi kirishi ishlatiladi; РУ muddati tugagan va hisob-fakturada kodi bor qatorlar to'xtatiladi. Jadval va CSV zaxira | Eldor |
| 2026-12-16 | Yuborilgan arizalar saytning umumiy bazasiga (`mxikApps/<shtrix-kod>`) ham yoziladi; sayt ularni ko'rsatadi, boshqa kompyuterdan takror ariza ketmaydi. Baza yozishni rad etsa, mahalliy jurnal ishlaydi | Eldor |
| 2026-12-16 | Oyna C variantida: chapda holat yorliqlari bilan ro'yxat, o'ngda tanlangan dori, arizaga ketadigan ma'lumot va RU rasmi | Eldor (Claude tavsiyasi) |
| 2026-12-16 | Har tekshiruvdagi Tasnif javoblari saytning umumiy bazasiga (`mxikCheck/<shtrix-kod>`) yoziladi; sayt «МХИК йўқ» ro'yxatini shundan tuzadi, ro'yxat dasturdagi holat bilan bir xil. Sayt manbasida ilgari kodi borlar ro'yxatga chiqmaydi | Eldor |
| 2026-12-17 | Tasnif rad etgan ariza qayta yuborilishi mumkin. Dastur «3. Обновить коды»da (va kirilgan bo'lsa «1. Проверить»da) Tasnif'dagi «Мои заявки» ro'yxatini o'qiydi: rad etilgan ariza sababi bilan yana ro'yxatga chiqadi (ogohlantirish, avtomatik belgilanmaydi), qabul qilinganining kodi olinadi. Avtomatik o'qib bo'lmasa, «Отказано — подать снова» tugmasi bor. Umumiy bazada `sentAt` tozalanadi | Eldor |
| 2026-12-17 | Brend va RU fayli kirill/lotin yozuvidan qat'i nazar topiladi («Primafer» = «Примафер», «RU» = «РУ»); RU fayli topilmasa papkadagi fayl nomlari ko'rsatiladi. Sayt manbasida Google jadval va CSV maydonlari yashiriladi | Claude (Eldor skrinshotlari bo'yicha) |
| 2026-12-21 | RU papkada topilmasa, mahsulotning Asl Belgisi kartasidagi «РУ / Регистрационное удостоверение» hujjati olinadi (sayt serveri `/asl/cards/<gtin>.json` → `/asl/file/<name>`, foydalanuvchining saytdagi kirishi bilan). Yo'riqnoma hech qachon RU deb olinmaydi; ikkita o'xshash hujjat bo'lsa taxmin qilinmaydi, hujjatlar ro'yxati ko'rsatiladi | Eldor |
| 2026-12-21 | Firebase qoidasida Asl ro'yxati `settings/aslUsers` dan o'qiladi (sayt ro'yxatni shu yerda saqlaydi; avvalgi faylda `aslUsers` deb xato yozilgan edi). Bazaga yozish xatosi sababi bilan ko'rsatiladi | Claude |
| 2026-12-23 | Server hujumdan keyin mxik bayan sayti yangi manzilda (`mxik.87-192-253-214.sslip.io`, hali yakuniy emas). Manzil Sozlamalarda o'zgartiriladi («Сайт» manbasi tanlanganda); eski manzil saqlangan sozlama o'zi yangisiga o'tadi. Yuborilgan arizalar ro'yxati yig'iladigan, ixcham va ichida aylanadigan bo'ldi (v0.3.5) | Eldor |
| 2026-12-23 | «Tuzatish» bo'limida dorilarni belgilab, faqat ularni qayta tekshirish («Belgilanganlarni tekshirish»). Qolgan qatorlar oldingi natijasi bilan qoladi, «Oxirgi tekshiruv» vaqti faqat to'liq tekshiruvda yangilanadi | Eldor |
| 2026-12-06 | Captchani dastur yozmaydi (so'ralgan, rad etilgan: 1-qoida) | Claude |
| 2026-12-06 | «Единица измерения» hamma dori uchun «штук (ампула)» (sozlamada o'zgartiriladi) | Claude, tasdiq kutilmoqda |

## Tuzilma

```
src/mxik_ariza/
  site.py        mxik bayan saytidan mahsulotlar ro'yxati (Asl Belgisi)
  shared.py      saytning umumiy bazasidagi arizalar ro'yxati (mxikApps)
  sheet.py       jadvalni o'qish (ustunlar sarlavha bo'yicha topiladi)
  catalog.py     mxik bayan katalogi: catalog.json + admin panelidan qo'shilgan kodlar
  namecheck.py   nomni katalog bilan solishtirish
  ru_files.py    RU PDF'ni topish va bitta rasmga aylantirish
  tasnif.py      tasnif.soliq.uz'dan shtrix-kod bo'yicha kod qidirish (ochiq qidiruv)
  journal.py     yuborilgan arizalar va olingan kodlar jurnali
  checker.py     1-qadam: tekshirish
  filler.py      2-qadam: saytdagi shaklni to'ldirish
  i18n.py        ikki til: xabarlar kodda o'zbekcha yoziladi, ruschasi shu faylda
  app.py         uch qadamni boshqarish, panel uchun holat
  panel.py/.html boshqaruv paneli (faqat shu kompyuterga xizmat qiladi)
tests/           testlar; tests/mock_site — sayt shaklining antd 4 bilan qurilgan nusxasi
installer/       Inno Setup skripti
.github/workflows/build.yml  test, .exe va setup yig'ish (Windows)
```

Foydalanuvchi ma'lumotlari: `%APPDATA%\mxik-ariza\` (config.json, journal.jsonl, log, brauzer profili).

## Saytdan aniqlanganlar (2026-12-06)

- Ariza shakli antd 4 Form. Maydon nomlari: `phone`, `category_id`, `class`, `subClass`, `position`,
  `productName`, `productBrand`, `productModel`, `productInfo`, `tnved`, `internationalCode`, `unit_id`,
  `packagingName`, `captcha`, `exemption`, `fileGuid`.
- Shakl bosh sahifadagi `p.cursor-pointer.underline` havolasi bilan ochiladi; kirilmagan bo'lsa `/sign-in`ga o'tadi.
- Kirish belgisi: `localStorage.token`.
- Yuborish: `POST /api/cls-api/user-products/add-product`. Muvaffaqiyat: HTTP 200.
- «Мои заявки»: `GET /api/cls-api/user-products/list?size=&page=` (Bearer `localStorage.token`).
  Javob `{data: [...], recordTotal}`; har yozuvda `internationalCode`, `statusCode` (0 rad etildi, 1 yangi,
  2 ko'rib chiqilmoqda, 3 qabul qilindi), `resultText` (rad sababi), `mxikCode`, `createdAt` (sana `dd.mm.yyyy …` ko'rinishida keladi; 2026-12-17 aniqlandi).
- Rasm: `POST /api/cls-api/file/upload`, faqat JPG/PNG, 2 MB dan kichik; arizaga faqat birinchi fayl qo'shiladi.
- Sayt shtrix-kod yozilganda `/mxik/search/by-params?gtin=` orqali kod borligini o'zi tekshiradi.
- Ro'yxat qiymatlari: ТОВАРЫ = 1; ЛЕКАРСТВЕННЫЕ СРЕДСТВА… = 413 → 15; МЕДИЦИНА (ЛЕКАРСТВЕННЫЕ СРЕДСТВА) = 61;
  «штук (ампула)» = 63.

## Hozirgi holat

- Tekshirish, yuborish, kodlarni yangilash qismlari yozilgan va testlangan (sayt nusxasida).
- Eldorning kompyuterida o'rnatildi (v0.1.0), CSV bilan tekshirish qadami ishladi, RU fayllari topildi.
- 2026-12-06: haqiqiy saytda 11 ta ariza yuborildi (v0.1.0–0.1.1), shakl to'ldirish va E-IMZO bilan kirish ishladi.
- Dastur ko'rinishidagi oyna (`--app`) Chromium'da sinalgan, Edge'da Eldorning kompyuterida tekshiriladi.
- `test_not_signed_in_waits_for_the_user_then_continues` Windows'dagi birinchi yig'ishda bir marta yiqildi,
  keyin o'tdi; sababi aniqlanmagan (vaqtga bog'liq bo'lishi mumkin).
- Setup har `main` yig'ilishida Releases sahifasiga chiqadi; o'zgarishda `__version__` oshiriladi.

- 2026-12-17: Firebase qoidalariga `mxikApps` va `mxikCheck` qo'shildi (admin va `aslUsers` o'qiy/yoza oladi); bazaga ruxsat xabari yo'qoldi.
- Brauzer sandbox bilan ochiladi («--no-sandbox» ogohlantirishi chiqmasin); ishga tushmasa sandboxsiz.

## Keyingi qadamlar

1. Setup faylini Eldorning kompyuteriga o'rnatish, birinchi dori (Бевиора) bilan haqiqiy saytda sinash.
2. «Единица измерения» bo'yicha tasdiq olish.
3. Sinovda chiqqan kamchiliklarni tuzatish.
