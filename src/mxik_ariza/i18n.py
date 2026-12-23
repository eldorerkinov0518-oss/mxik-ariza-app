"""Two interface languages: Russian (default) and Uzbek.

Messages are written in Uzbek in the code; tr() returns the Russian text when the
interface language is Russian. A message without a translation stays in Uzbek,
and tests/test_i18n.py fails until the translation is added here.
"""

LANGUAGES = ("ru", "uz")
_lang = "uz"


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in LANGUAGES else "ru"


def get_language() -> str:
    return _lang


def tr(text: str, /, **values) -> str:
    template = RU.get(text, text) if _lang == "ru" else text
    return template.format(**values) if values else template


RU = {
    # sheet
    "Jadval bo'sh.": "Таблица пуста.",
    "Jadvalda «{title}» ustuni topilmadi.": "В таблице не найден столбец «{title}».",
    "CSV faylni o'qib bo'lmadi: {error}": "Не удалось прочитать CSV-файл: {error}",
    "CSV fayl UTF-8 emas. Google Sheets'dan qayta yuklab oling.": "CSV-файл не в кодировке UTF-8. Скачайте его из Google Таблиц заново.",
    # catalog
    "Katalog fayli kutilgan ko'rinishda emas.": "Файл каталога имеет неожиданный формат.",
    "Katalogni yuklab bo'lmadi: {error}": "Не удалось загрузить каталог: {error}",
    "Katalogga yangi qo'shilgan kodlar o'qilmadi: {error}": "Не удалось прочитать недавно добавленные в каталог коды: {error}",
    # name check
    "Shtrix-kod mxik bayan katalogida yo'q.": "Штрих-кода нет в каталоге mxik bayan.",
    "Brend farq qiladi: katalogda «{brand}».": "Бренд отличается: в каталоге «{brand}».",
    "Dori shakli yoki dozasi farq qiladi: katalogda «{form}».": "Лекарственная форма или дозировка отличается: в каталоге «{form}».",
    "Nomda qadoq soni (№) ko'rsatilmagan.": "В названии не указано количество в упаковке (№).",
    "Qadoq soni farq qiladi: nomda №{in_name}, katalogda {in_catalog} ta ampula.": "Количество в упаковке отличается: в названии №{in_name}, в каталоге {in_catalog} амп.",
    "Nomdagi №{in_name} «Ед-изм» ustunidagi №{in_pack} ga mos emas.": "№{in_name} в названии не совпадает с №{in_pack} в столбце «Ед-изм».",
    # RU files
    "RU papkasi ochilmadi ({root}): {error}": "Папка с РУ не открылась ({root}): {error}",
    "«{brand}» nomli papka topilmadi.": "Папка с названием «{brand}» не найдена.",
    "«{brand}» uchun bir nechta papka bor: {folders}.": "Для «{brand}» найдено несколько папок: {folders}.",
    "«{folder}» papkasi o'qilmadi: {error}": "Папка «{folder}» не прочиталась: {error}",
    "«{folder}» papkasida bir nechta RU fayli bor: {names}.": "В папке «{folder}» несколько файлов РУ: {names}.",
    "PDF ochilmadi: {error}": "PDF не открылся: {error}",
    "PDF ichida bo'sh bo'lmagan bet yo'q.": "В PDF нет непустых страниц.",
    "RU rasmi 2 MB dan kichik qilib bo'lmadi.": "Изображение РУ не удалось уменьшить до 2 МБ.",
    # tasnif lookup
    "tasnif.soliq.uz javob bermadi: {error}": "tasnif.soliq.uz не ответил: {error}",
    # settings
    "Telefon raqami 9 ta raqam bo'lishi kerak (+998 dan keyingi qismi).": "Номер телефона должен состоять из 9 цифр (часть после +998).",
    "RU papkasi ko'rsatilmagan.": "Не указана папка с РУ.",
    "Jadvalning CSV fayli ko'rsatilmagan.": "Не выбран CSV-файл таблицы.",
    "Google jadval ID ko'rsatilmagan.": "Не указана ссылка или ID Google Таблицы.",
    # mxik bayan site
    "Saytdan kelgan ro'yxat kutilgan ko'rinishda emas.": "Список с сайта пришёл в неожиданном формате.",
    "Saytga ulanib bo'lmadi: {error}": "Не удалось подключиться к сайту: {error}",
    "Saytdagi kirish muddati tugagan.": "Срок входа на сайт истёк.",
    "Sizga saytning Asl Belgisi sahifasi ochilmagan. Admin sizni «Ходимлар» ro'yxatida belgilashi kerak.": "Вам не открыта страница Asl Belgisi на сайте. Администратор должен отметить вас в списке «Сотрудники».",
    "mxik bayan sayti manzili ko'rsatilmagan.": "Не указан адрес сайта mxik bayan.",
    "mxik bayan sayti ochilmadi: {error}": "Сайт mxik bayan не открылся: {error}",
    "Ochilgan oynada mxik bayan saytiga kiring va «Tekshirish»ni qayta bosing.": "Войдите на сайт mxik bayan в открывшемся окне и снова нажмите «Проверить».",
    "РУ muddati tugagan: {day}.": "Срок РУ истёк: {day}.",
    "Hisob-fakturalarda bu shtrix-kod uchun {code} kodi ishlatilgan. Yangi ariza berishdan oldin tekshiring.": "В счетах-фактурах для этого штрих-кода используется код {code}. Проверьте, прежде чем подавать новую заявку.",
    # shared application log on the site
    "Sayt bazasiga ulanib bo'lmadi: {error}": "Не удалось подключиться к базе сайта: {error}",
    "Sayt bazasi arizalar ro'yxatiga ruxsat bermadi. Admin bazaga qoida qo'shishi kerak.": "База сайта не дала доступа к списку заявок. Администратору нужно добавить правило в базу.",
    "Shtrix-kod noto'g'ri: {gtin}": "Неверный штрих-код: {gtin}",
    "Arizalar sayt ro'yxatiga yozilmadi, faqat shu kompyuterda saqlandi.": "Заявки не записались в список на сайте, сохранены только на этом компьютере.",
    # check step
    "Tekshirilmoqda: {name}": "Проверяется: {name}",
    "Shu shtrix-kod {row}-qatorda ham bor, ariza o'sha qator bo'yicha.": "Этот штрих-код есть и в строке {row}, заявка идёт по той строке.",
    "shtrix-kod": "штрих-код",
    "RU raqami («Описание (RU)»)": "номер РУ («Описание (RU)»)",
    "ТНВЭД kodi": "код ТНВЭД",
    "Jadvalda yo'q: {fields}.": "В таблице не заполнено: {fields}.",
    "Kod bor-yo'qligi tekshirilmadi: {error}": "Не удалось проверить, есть ли уже код: {error}",
    "RU fayli rasmga aylantirilmadi: {error}": "Не удалось преобразовать файл РУ в изображение: {error}",
    # form filling
    "Sayt xabari: {text}": "Сообщение сайта: {text}",
    "Sayt ochilmadi: {error}": "Сайт не открылся: {error}",
    "Saytga kirilmagan.": "Вход на сайт не выполнен.",
    "Bosh sahifada ariza havolasi topilmadi. Sayt o'zgargan bo'lishi mumkin.": "На главной странице не найдена ссылка на заявку. Возможно, сайт изменился.",
    "Sayt qayta kirishni so'radi.": "Сайт попросил войти заново.",
    "Ariza oynasi ochilmadi. Sayt o'zgargan bo'lishi mumkin.": "Окно заявки не открылось. Возможно, сайт изменился.",
    "«{title}» ni tanlab bo'lmadi: ro'yxat ochilmadi.": "Не удалось выбрать «{title}»: список не открылся.",
    "«{title}» tanlanmadi, o'rniga «{chosen}» chiqdi.": "«{title}» не выбралось, вместо него стоит «{chosen}».",
    "«{title}» sayt ro'yxatida topilmadi.": "«{title}» не найдено в списке на сайте.",
    "Telefon raqami maydonga to'g'ri yozilmadi.": "Номер телефона не удалось правильно ввести в поле.",
    "Sayt RU rasmini qabul qilmadi (formati yoki hajmi mos emas).": "Сайт не принял изображение РУ (не подходит формат или размер).",
    "RU rasmi saytga yuklanmadi.": "Изображение РУ не загрузилось на сайт.",
    "RU rasmi 90 soniyada yuklanmadi.": "Изображение РУ не загрузилось за 90 секунд.",
    "Shakl maydoni topilmadi yoki javob bermadi: {error}": "Поле формы не найдено или не отвечает: {error}",
    "Brauzer xatosi: {error}": "Ошибка браузера: {error}",
    "telefon": "телефон",
    "nom": "название",
    "RU raqami": "номер РУ",
    "ТНВЭД": "ТНВЭД",
    "qadoq nomi": "упаковка",
    "guruh": "группа",
    "klass": "класс",
    "podklass": "подкласс",
    "pozitsiya": "позиция",
    "o'lchov birligi": "единица измерения",
    "Shakl to'g'ri to'lmadi: {fields}. Ariza yuborilmasin.": "Форма заполнилась неверно: {fields}. Заявку отправлять нельзя.",
    # app
    "Kutilmagan xato: {error}": "Непредвиденная ошибка: {error}",
    "Sozlamalar saqlandi.": "Настройки сохранены.",
    "CSV fayl bo'sh.": "CSV-файл пуст.",
    "CSV fayl juda katta.": "CSV-файл слишком большой.",
    "CSV fayl qabul qilindi. Endi «Tekshirish»ni bosing.": "CSV-файл принят. Теперь нажмите «Проверить».",
    "Google jadval yuklanmadi: {error}": "Google Таблица не загрузилась: {error}",
    "Google jadval o'qilmadi. Ochilgan oynada Google hisobingizga kiring va «Tekshirish»ni qayta bosing. Google kirishga ruxsat bermasa, Sozlamalarda CSV faylni tanlang.": "Google Таблица не прочиталась. В открывшейся вкладке войдите в аккаунт Google и снова нажмите «Проверить». Если Google не разрешает вход, выберите CSV-файл в настройках.",
    "Avval sozlamalarni to'ldiring: {problems}": "Сначала заполните настройки: {problems}",
    "Jadval o'qilmoqda…": "Читается таблица…",
    "Katalog yuklanmoqda…": "Загружается каталог…",
    "Tekshirildi: {total} qator, {ready} tasi tayyor, {warned} tasi ogohlantirish bilan.": "Проверено строк: {total}, из них готово к заявке: {ready}, с предупреждением: {warned}.",
    "Saytga kirilmagan. Brauzer oynasida tasnif.soliq.uz'ga E-IMZO bilan kiring, dastur o'zi davom etadi.": "Вход на сайт не выполнен. Войдите на tasnif.soliq.uz через E-IMZO в окне браузера, программа продолжит сама.",
    "Ariza uchun tayyor qator belgilanmagan.": "Не отмечено ни одной строки, готовой к заявке.",
    "Qayta tekshirish kerak.": "Нужна повторная проверка.",
    "{n}/{total}: {name} — shakl to'ldirilmoqda…": "{n}/{total}: {name} — заполняется форма…",
    "Sayt bu shtrix-kodga kod borligini aytdi: {text}": "Сайт сообщил, что для этого штрих-кода уже есть код: {text}",
    "Saytga kirib bo'lmadi.": "Не удалось войти на сайт.",
    "{n}/{total}: {name} — captchani yozing va «Отправить»ni bosing.": "{n}/{total}: {name} — введите символы с картинки и нажмите «Отправить».",
    "Sayt arizani qabul qilmadi ({text}). Captchani yangilab, qayta urinib ko'ring. {waiting}": "Сайт не принял заявку ({text}). Обновите картинку и попробуйте ещё раз. {waiting}",
    "Qayta tekshirish uchun dori belgilanmagan.": "Не выбраны препараты для повторной проверки.",
    "Yuborilgan arizalar: {sent} ta.": "Отправлено заявок: {sent}.",
    " To'xtatildi.": " Остановлено.",
    "Kod qidirilmoqda: {n}/{total}…": "Идёт поиск кода: {n}/{total}…",
    "Javob kutayotgan arizalar: {waiting} ta, yangi kod: {found} ta.": "Заявок в ожидании ответа: {waiting}, новых кодов: {found}.",
    # start-up
    "Brauzer ochilmadi.": "Браузер не открылся.",
    "Dastur allaqachon ochiq bo'lishi mumkin. Microsoft Edge yoki Google Chrome o'rnatilganini ham tekshiring.": "Возможно, программа уже открыта. Проверьте также, что установлен Microsoft Edge или Google Chrome.",
    "Dastur xato bilan to'xtadi: {error}": "Программа остановилась с ошибкой: {error}",
    "Batafsil: {path}": "Подробности: {path}",
    "«{folder}» papkasida PDF fayl yo'q.": "В папке «{folder}» нет PDF-файлов.",
    "«{folder}» papkasida nomida «РУ» bor PDF yo'q. Bor fayllar: {names}. RU faylining nomiga «РУ» so'zini qo'shing.": "В папке «{folder}» нет PDF с «РУ» в названии. Есть файлы: {names}. Добавьте «РУ» в название файла РУ.",
    "Oldingi ariza rad etilgan: {reason} Sababini tuzatgandan keyin belgilab, qayta yuboring.": "Предыдущая заявка отклонена: {reason} Исправьте причину, затем отметьте строку и подайте заново.",
    "sabab ko'rsatilmagan.": "причина не указана.",
    "Arizalar ro'yxati o'qilmadi: {error}": "Не удалось прочитать список заявок: {error}",
    "Arizalar ro'yxati o'qilmadi: HTTP {status}": "Не удалось прочитать список заявок: HTTP {status}",
    "Arizalar ro'yxati kutilmagan ko'rinishda keldi. Sayt o'zgargan bo'lishi mumkin.": "Список заявок пришёл в неожиданном виде. Возможно, сайт изменился.",
    "Tasnif'dagi arizalar holati o'qilmoqda…": "Читаю статусы заявок в Тасниф…",
    "Rad etilgan arizalarni ko'rish uchun brauzer oynasida tasnif.soliq.uz'ga kiring.": "Чтобы увидеть отклонённые заявки, войдите на tasnif.soliq.uz в окне браузера.",
    "Rad etilgan arizalar: {n} ta. Ular yana «Tayyor» bo'limida, ogohlantirish bilan.": "Отклонённых заявок: {n}. Они снова в разделе «Готово» с предупреждением.",
    "Bu shtrix-kod bo'yicha javob kutayotgan ariza yo'q.": "По этому штрих-коду нет заявки, ожидающей ответа.",
    "Foydalanuvchi rad etilgan deb belgiladi.": "Отмечено пользователем как отклонённая.",
    "Qayta yuborish uchun «1. Tekshirish»ni bosing.": "Чтобы подать снова, нажмите «1. Проверить».",
    "Ariza rad etilgan deb belgilandi. Endi «1. Tekshirish»ni bosing.": "Заявка отмечена как отклонённая. Теперь нажмите «1. Проверить».",
    "Rasm ochilmadi: {error}": "Не удалось открыть изображение: {error}",
    "Asl Belgisi kartasi saytda hali yo'q.": "Карточки Asl Belgisi на сайте ещё нет.",
    "Asl Belgisi kartasida hujjat yo'q.": "В карточке Asl Belgisi нет документов.",
    "Asl Belgisi kartasida RU hujjati aniqlanmadi. Hujjatlar: {names}.": "В карточке Asl Belgisi не найден документ РУ. Документы: {names}.",
    "Asl Belgisi kartasidan RU olinmadi: {error}": "Не удалось получить РУ из карточки Asl Belgisi: {error}",
    "Asl Belgisi'dagi RU fayli rasmga aylantirilmadi: {error}": "Файл РУ из Asl Belgisi не удалось превратить в изображение: {error}",
    "RU Asl Belgisi kartasidan olinmoqda: {name}": "Беру РУ из карточки Asl Belgisi: {name}",
}
