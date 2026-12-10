# MXIK ariza

BAYAN MEDICAL uchun: «Свод кодов» jadvalidagi MXIK kodi yo'q dorilarga tasnif.soliq.uz saytida
yangi kod arizasini tayyorlaydigan dastur.

## Nima qiladi

1. **Tekshirish.** Jadvaldan «Асл белгиси» = «Опубликованные» va «ИКПУ» bo'sh qatorlarni oladi, nomni
   mxik bayan katalogi bilan solishtiradi, RU PDF faylini topib rasmga aylantiradi, saytda kod hali
   berilmaganini tekshiradi.
2. **Ariza berish.** Belgilangan dorilar uchun saytdagi shaklni to'ldiradi va RU rasmini biriktiradi.
   Captchani yozish va «Отправить»ni bosish foydalanuvchida qoladi.
3. **Kodlarni yangilash.** Yuborilgan arizalar bo'yicha berilgan kodni saytdan qidirib ko'rsatadi.

Dastur Google jadvalga hech narsa yozmaydi.

## O'rnatish

GitHub'dagi oxirgi yig'ilgan `MXIK-ariza-setup.exe` faylini yuklab, ishga tushiring. Administrator huquqi
kerak emas. Kompyuterda Microsoft Edge yoki Google Chrome bo'lishi kerak.

Birinchi ishga tushirishda «Sozlamalar»da telefon raqamini kiriting va jadval manbasini tanlang.

## Dasturchilar uchun

```
pip install -e ".[dev]"
python -m playwright install chromium
cd tests/mock_site && npm install && npm run build && cd ../..
pytest -q
python -m mxik_ariza
```

Loyiha qoidalari va holati: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).
