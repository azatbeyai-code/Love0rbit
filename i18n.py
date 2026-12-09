"""User-facing Uzbek, Russian and English strings for LoveOrbit."""
TEXTS = {
    "registration_name_prompt": {
        "uz": "💞 <b>Love0rbit</b>ga xush kelibsiz!\n\nIsmingizni kiriting:",
        "ru": "💞 Добро пожаловать в <b>Love0rbit</b>!\n\nВведите своё имя:",
        "en": "💞 Welcome to <b>Love0rbit</b>!\n\nEnter your name:",
    },
    "registration_name_invalid": {
        "uz": "Ism 2–30 ta belgidan iborat bo‘lsin.",
        "ru": "Имя должно содержать от 2 до 30 символов.",
        "en": "Name must contain 2–30 characters.",
    },
    "registration_age_prompt": {
        "uz": "Yoshingizni kiriting (18–99).",
        "ru": "Введите возраст (18–99).",
        "en": "Enter your age (18–99).",
    },
    "registration_age_invalid": {
        "uz": "Yoshingizni raqam bilan kiriting.",
        "ru": "Введите возраст цифрами.",
        "en": "Enter your age using digits.",
    },
    "underage": {
        "uz": "Kechirasiz, Love0rbit faqat 18 yoshdan kattalar uchun.",
        "ru": "Извините, Love0rbit доступен только пользователям старше 18 лет.",
        "en": "Sorry, Love0rbit is only for users aged 18 and over.",
    },
    "age_range": {
        "uz": "Yosh 18–99 oralig‘ida bo‘lishi kerak.",
        "ru": "Возраст должен быть от 18 до 99 лет.",
        "en": "Age must be between 18 and 99.",
    },
    "gender_prompt": {
        "uz": "Jinsingizni tanlang:",
        "ru": "Выберите свой пол:",
        "en": "Choose your gender:",
    },
    "gender_invalid": {
        "uz": "Erkak yoki Ayol variantidan birini tanlang.",
        "ru": "Выберите «Мужчина» или «Женщина».",
        "en": "Choose Male or Female.",
    },
    "preference_prompt": {
        "uz": "Kim bilan tanishmoqchisiz?",
        "ru": "С кем вы хотите познакомиться?",
        "en": "Who would you like to meet?",
    },
    "preference_invalid": {
        "uz": "Berilgan variantlardan birini tanlang.",
        "ru": "Выберите один из предложенных вариантов.",
        "en": "Choose one of the available options.",
    },
    "city_prompt": {
        "uz": "Shahar yoki hududingizni kiriting:",
        "ru": "Укажите свой город или регион:",
        "en": "Enter your city or region:",
    },
    "city_invalid": {
        "uz": "Shahar nomi 2–50 ta belgidan iborat bo‘lsin.",
        "ru": "Название города должно содержать 2–50 символов.",
        "en": "City name must contain 2–50 characters.",
    },
    "bio_prompt": {
        "uz": "O‘zingiz haqingizda qisqacha yozing (10–300 belgi).",
        "ru": "Кратко расскажите о себе (10–300 символов).",
        "en": "Write a short description about yourself (10–300 characters).",
    },
    "bio_invalid": {
        "uz": "Tavsif 10–300 ta belgidan iborat bo‘lsin.",
        "ru": "Описание должно содержать 10–300 символов.",
        "en": "Description must contain 10–300 characters.",
    },
    "photo_prompt": {
        "uz": "Anketangiz uchun bitta surat yuboring. Surat yubormaslik uchun /skip yozing.",
        "ru": "Отправьте одно фото для анкеты. Чтобы пропустить, отправьте /skip.",
        "en": "Send one profile photo. Send /skip to continue without a photo.",
    },
    "photo_invalid": {
        "uz": "Iltimos, surat yuboring yoki /skip yozing.",
        "ru": "Отправьте фото или используйте /skip.",
        "en": "Please send a photo or use /skip.",
    },
    "profile_created": {
        "uz": "✅ Anketangiz yaratildi!",
        "ru": "✅ Ваша анкета создана!",
        "en": "✅ Your profile has been created!",
    },
    "profile_ready": {
        "uz": "✅ Anketangiz tayyor! Endi tanishuvni boshlashingiz mumkin.",
        "ru": "✅ Анкета готова! Теперь можно начинать знакомиться.",
        "en": "✅ Your profile is ready! You can start discovering people.",
    },
    "not_registered": {
        "uz": "Avval /start orqali anketangizni yarating.",
        "ru": "Сначала создайте анкету через /start.",
        "en": "Create your profile first using /start.",
    },
    "banned": {
        "uz": "Hisobingiz moderator tomonidan cheklangan.",
        "ru": "Ваш аккаунт ограничен модератором.",
        "en": "Your account has been restricted by a moderator.",
    },
    "consent_required": {
        "uz": "Davom etish uchun /start orqali qoidalarga rozilik bering.",
        "ru": "Чтобы продолжить, примите правила через /start.",
        "en": "Accept the terms through /start to continue.",
    },
    "no_profiles": {
        "uz": "Hozircha yangi anketa topilmadi. Keyinroq yana urinib ko‘ring.",
        "ru": "Пока новых анкет нет. Попробуйте позже.",
        "en": "No new profiles are available right now. Please try again later.",
    },
    "no_matches": {
        "uz": "Hali o‘zaro Like yo‘q. Odamlarni ko‘rish bo‘limidan boshlang.",
        "ru": "Взаимных лайков пока нет. Начните с просмотра анкет.",
        "en": "No mutual matches yet. Start by browsing profiles.",
    },
    "matches_title": {
        "uz": "💞 <b>O‘zaro matchlaringiz:</b>",
        "ru": "💞 <b>Ваши взаимные совпадения:</b>",
        "en": "💞 <b>Your mutual matches:</b>",
    },
    "likes_empty": {
        "uz": "Hozircha sizga Like yuborganlar yo‘q. ❤️",
        "ru": "Пока никто не поставил вам Like. ❤️",
        "en": "No one has liked your profile yet. ❤️",
    },
    "likes_title": {
        "uz": "❤️ <b>Sizga Like yuborganlar</b>\nProfilni ochish uchun tanlang:",
        "ru": "❤️ <b>Кто поставил вам Like</b>\nВыберите анкету, чтобы открыть её:",
        "en": "❤️ <b>People who liked you</b>\nChoose a profile to open it:",
    },
    "filter_min_prompt": {
        "uz": "Eng kichik yoshni kiriting (18–99):",
        "ru": "Укажите минимальный возраст (18–99):",
        "en": "Enter the minimum age (18–99):",
    },
    "filter_max_prompt": {
        "uz": "Eng katta yoshni kiriting:",
        "ru": "Укажите максимальный возраст:",
        "en": "Enter the maximum age:",
    },
    "filter_age_invalid": {
        "uz": "Yoshni raqam bilan kiriting (18–99).",
        "ru": "Введите возраст цифрами (18–99).",
        "en": "Enter an age using digits (18–99).",
    },
    "filter_min_range": {
        "uz": "Eng kichik yosh 18–99 oralig‘ida bo‘lishi kerak.",
        "ru": "Минимальный возраст должен быть от 18 до 99 лет.",
        "en": "Minimum age must be between 18 and 99.",
    },
    "filter_max_range": {
        "uz": "Eng katta yosh {minimum}–99 oralig‘ida bo‘lishi kerak.",
        "ru": "Максимальный возраст должен быть от {minimum} до 99 лет.",
        "en": "Maximum age must be between {minimum} and 99.",
    },
    "filter_age_saved": {
        "uz": "✅ Yosh filtri saqlandi: {minimum}–{maximum}.",
        "ru": "✅ Фильтр возраста сохранён: {minimum}–{maximum}.",
        "en": "✅ Age filter saved: {minimum}–{maximum}.",
    },
    "filter_city_prompt": {
        "uz": "Qidiriladigan shahar nomini yozing. Barcha shaharlar uchun «0» yuboring:",
        "ru": "Введите город для поиска. Отправьте «0», чтобы искать во всех городах:",
        "en": "Enter a city to search. Send “0” to search all cities:",
    },
    "filter_city_invalid": {
        "uz": "Shahar nomi 2–50 belgi bo‘lsin yoki «0» yuboring.",
        "ru": "Название города должно содержать 2–50 символов или отправьте «0».",
        "en": "City name must contain 2–50 characters, or send “0”.",
    },
    "filter_city_saved": {
        "uz": "✅ Shahar filtri saqlandi: {city}.",
        "ru": "✅ Фильтр города сохранён: {city}.",
        "en": "✅ City filter saved: {city}.",
    },
    "filter_reset": {
        "uz": "♻️ Qidiruv filtrlari tozalandi.",
        "ru": "♻️ Фильтры поиска сброшены.",
        "en": "♻️ Search filters have been reset.",
    },
    "chat_no_match": {
        "uz": "Suhbatlar uchun avval o‘zaro match kerak.",
        "ru": "Чтобы начать переписку, сначала нужен взаимный match.",
        "en": "You need a mutual match before starting a chat.",
    },
    "chat_choose": {
        "uz": "Kimga yozmoqchisiz?",
        "ru": "Кому хотите написать?",
        "en": "Who would you like to message?",
    },
    "chat_stop": {
        "uz": "Suhbat rejimi tugadi.",
        "ru": "Режим переписки завершён.",
        "en": "Chat mode has ended.",
    },
    "chat_rate_limit": {
        "uz": "Xabar yuborish tezligi cheklangan. Bir daqiqadan so‘ng urinib ko‘ring.",
        "ru": "Слишком много сообщений. Попробуйте через минуту.",
        "en": "Message rate limit reached. Please try again in a minute.",
    },
    "chat_sent": {
        "uz": "Yuborildi ✓",
        "ru": "Отправлено ✓",
        "en": "Sent ✓",
    },
    "chat_failed": {
        "uz": "Xabar yetkazilmadi. Foydalanuvchi botni bloklagan bo‘lishi mumkin.",
        "ru": "Не удалось доставить сообщение. Возможно, пользователь заблокировал бота.",
        "en": "Message could not be delivered. The user may have blocked the bot.",
    },
    "report_prompt": {
        "uz": "Shikoyat sababini yozing (yoki /cancel):",
        "ru": "Опишите причину жалобы (или /cancel):",
        "en": "Describe the reason for the report (or /cancel):",
    },
    "report_limit": {
        "uz": "Bir kunda ko‘pi bilan 5 ta shikoyat yuborish mumkin.",
        "ru": "Можно отправить не более 5 жалоб в день.",
        "en": "You can submit up to 5 reports per day.",
    },
    "report_not_found": {
        "uz": "Shikoyat qilinadigan profil topilmadi.",
        "ru": "Профиль для жалобы не найден.",
        "en": "The profile to report could not be found.",
    },
    "report_sent": {
        "uz": "Shikoyatingiz moderatorlarga yuborildi. Rahmat.",
        "ru": "Ваша жалоба отправлена модераторам. Спасибо.",
        "en": "Your report has been sent to the moderators. Thank you.",
    },
    "support_prompt": {
        "uz": "✉️ Xabaringizni yozing yoki rasm/video yuboring. Xabar yuborilishi bilan murojaat ochiladi. Bekor qilish: /cancel",
        "ru": "✉️ Напишите сообщение или отправьте фото/видео. Обращение будет создано сразу после отправки. Отмена: /cancel",
        "en": "✉️ Write your message or send a photo/video. Your ticket is created as soon as you send it. Cancel: /cancel",
    },
    "support_sent": {
        "uz": "✅ Murojaatingiz #{ticket_id} administratorga yuborildi. Javob shu bot orqali keladi.",
        "ru": "✅ Обращение #{ticket_id} отправлено администратору. Ответ придёт через этого бота.",
        "en": "✅ Ticket #{ticket_id} was sent to the administrator. The reply will arrive through this bot.",
    },
    "support_limit": {
        "uz": "Bir soat ichida ko‘pi bilan 3 ta murojaat yuborishingiz mumkin.",
        "ru": "Можно отправить не более 3 обращений в час.",
        "en": "You can submit up to 3 support tickets per hour.",
    },
    "help_text": {
        "uz": "Love0rbit — 18+ tanishuv platformasi. Pastdagi menyudan anketalarni ko‘ring, Like yuboring, o‘zaro matchdan so‘ng suhbatlashing. Profil, qidiruv, Premium va maxfiylik sozlamalari ham menyuda. Shubhali profilni bloklang yoki shikoyat qiling.",
        "ru": "Love0rbit — платформа знакомств 18+. Используйте меню ниже: просматривайте анкеты, ставьте Like и общайтесь после взаимного совпадения. Профиль, поиск, Premium и настройки приватности доступны в меню. Подозрительные анкеты можно блокировать или отправлять жалобы.",
        "en": "Love0rbit is an 18+ dating platform. Use the menu below to browse profiles, send Likes and chat after a mutual match. Profile, search, Premium and privacy settings are available from the menu. Block or report suspicious profiles.",
    },
}

TEXTS.update({
    "profile_bio_missing": {
        "uz": "Tavsif kiritilmagan",
        "ru": "Описание не указано",
        "en": "No description provided",
    },
    "profile_like": {"uz": "❤️ Like", "ru": "❤️ Нравится", "en": "❤️ Like"},
    "profile_skip": {"uz": "➡️ O‘tkazish", "ru": "➡️ Пропустить", "en": "➡️ Skip"},
    "profile_report": {"uz": "🚩 Shikoyat", "ru": "🚩 Пожаловаться", "en": "🚩 Report"},
    "profile_block": {"uz": "⛔ Bloklash", "ru": "⛔ Заблокировать", "en": "⛔ Block"},
    "profile_city_label": {"uz": "📍", "ru": "📍", "en": "📍"},
    "profile_bio_label": {"uz": "📝", "ru": "📝", "en": "📝"},
})

TEXTS.update({
    "filter_age_button": {
        "uz": "🎂 Yosh oralig‘ini o‘zgartirish",
        "ru": "🎂 Изменить возрастной диапазон",
        "en": "🎂 Change age range",
    },
    "filter_city_button": {
        "uz": "📍 Shaharni tanlash",
        "ru": "📍 Выбрать город",
        "en": "📍 Choose city",
    },
    "filter_reset_button": {
        "uz": "♻️ Filtrlarni tozalash",
        "ru": "♻️ Сбросить фильтры",
        "en": "♻️ Reset filters",
    },
    "filters_title": {
        "uz": "🎯 <b>Qidiruv filtrlari</b>\n\nYosh: {min_age}–{max_age}\nShahar: {city}\nJins: {preference}\n\nFiltrlar anketalarni ko‘rishda qo‘llanadi.",
        "ru": "🎯 <b>Фильтры поиска</b>\n\nВозраст: {min_age}–{max_age}\nГород: {city}\nПол: {preference}\n\nФильтры применяются при просмотре анкет.",
        "en": "🎯 <b>Search filters</b>\n\nAge: {min_age}–{max_age}\nCity: {city}\nGender: {preference}\n\nFilters apply when browsing profiles.",
    },
    "all_cities": {"uz": "Barcha shaharlar", "ru": "Все города", "en": "All cities"},
    "any_gender": {"uz": "Farqi yo‘q", "ru": "Неважно", "en": "No preference"},
    "filter_saved": {"uz": "Saqlandi", "ru": "Сохранено", "en": "Saved"},
})

TEXTS.update({
    "gender_male": {"uz": "Erkak", "ru": "Мужчина", "en": "Male"},
    "gender_female": {"uz": "Ayol", "ru": "Женщина", "en": "Female"},
})

TEXTS.update({
    "chat_mutual_required": {
        "uz": "Faqat o‘zaro match bilan yozishish mumkin.",
        "ru": "Переписка доступна только после взаимного совпадения.",
        "en": "You can chat only after a mutual match.",
    },
    "chat_intro": {
        "uz": "💬 {name} bilan maxfiy suhbat. Xabarlaringiz bot orqali yetkaziladi. To‘xtatish: /stopchat",
        "ru": "💬 Личный чат с {name}. Сообщения доставляются через бота. Завершить: /stopchat",
        "en": "💬 Private chat with {name}. Messages are relayed by the bot. Stop: /stopchat",
    },
    "chat_blocked": {
        "uz": "Bu foydalanuvchi bilan aloqa cheklangan.",
        "ru": "Связь с этим пользователем ограничена.",
        "en": "Contact with this user is restricted.",
    },
    "chat_target_missing": {
        "uz": "Bu profil hozir mavjud emas.",
        "ru": "Этот профиль сейчас недоступен.",
        "en": "This profile is no longer available.",
    },
})

TEXTS.update({
    "profile_edit_title": {
        "uz": "Profilingizni tahrirlash:",
        "ru": "Редактировать анкету:",
        "en": "Edit your profile:",
    },
    "edit_name_button": {"uz": "✏️ Ism", "ru": "✏️ Имя", "en": "✏️ Name"},
    "edit_age_button": {"uz": "🎂 Yosh", "ru": "🎂 Возраст", "en": "🎂 Age"},
    "edit_city_button": {"uz": "📍 Shahar", "ru": "📍 Город", "en": "📍 City"},
    "edit_bio_button": {"uz": "📝 Tavsif", "ru": "📝 О себе", "en": "📝 Bio"},
    "edit_photo_button": {"uz": "🖼 Suratni almashtirish", "ru": "🖼 Изменить фото", "en": "🖼 Change photo"},
    "edit_name_prompt": {"uz": "Ismingizni kiriting (2–30 belgi):", "ru": "Введите имя (2–30 символов):", "en": "Enter your name (2–30 characters):"},
    "edit_age_prompt": {"uz": "Yoshingizni kiriting (18–99):", "ru": "Введите возраст (18–99):", "en": "Enter your age (18–99):"},
    "edit_city_prompt": {"uz": "Shahar nomini kiriting (2–50 belgi):", "ru": "Введите город (2–50 символов):", "en": "Enter your city (2–50 characters):"},
    "edit_bio_prompt": {"uz": "O‘zingiz haqingizda yozing (10–300 belgi):", "ru": "Расскажите о себе (10–300 символов):", "en": "Write about yourself (10–300 characters):"},
    "edit_photo_prompt": {"uz": "Yangi profil suratingizni yuboring. Olib tashlash uchun /removephoto yozing:", "ru": "Отправьте новое фото профиля. Для удаления отправьте /removephoto:", "en": "Send a new profile photo. Send /removephoto to remove it:"},
    "edit_name_invalid": {"uz": "Ism 2–30 belgi bo‘lishi kerak.", "ru": "Имя должно содержать 2–30 символов.", "en": "Name must contain 2–30 characters."},
    "edit_age_invalid": {"uz": "Yoshni raqam bilan kiriting.", "ru": "Введите возраст цифрами.", "en": "Enter your age using digits."},
    "edit_city_invalid": {"uz": "Shahar nomi 2–50 belgi bo‘lishi kerak.", "ru": "Название города должно содержать 2–50 символов.", "en": "City name must contain 2–50 characters."},
    "edit_bio_invalid": {"uz": "Tavsif 10–300 belgi bo‘lishi kerak.", "ru": "Описание должно содержать 10–300 символов.", "en": "Bio must contain 10–300 characters."},
    "profile_updated_name": {"uz": "✅ Ismingiz yangilandi.", "ru": "✅ Имя обновлено.", "en": "✅ Your name was updated."},
    "profile_updated_age": {"uz": "✅ Yoshingiz yangilandi.", "ru": "✅ Возраст обновлён.", "en": "✅ Your age was updated."},
    "profile_updated_city": {"uz": "✅ Shahringiz yangilandi.", "ru": "✅ Город обновлён.", "en": "✅ Your city was updated."},
    "profile_updated_bio": {"uz": "✅ Tavsifingiz yangilandi.", "ru": "✅ Описание обновлено.", "en": "✅ Your bio was updated."},
    "profile_updated_photo": {"uz": "✅ Profil surati yangilandi.", "ru": "✅ Фото профиля обновлено.", "en": "✅ Profile photo updated."},
    "profile_removed_photo": {"uz": "Profil surati olib tashlandi.", "ru": "Фото профиля удалено.", "en": "Profile photo removed."},
    "profile_hidden": {"uz": "Profilingiz boshqalarga ko‘rinmaydi. Qayta faollashtirish uchun /show yozing.", "ru": "Ваша анкета скрыта. Чтобы снова показать её, отправьте /show.", "en": "Your profile is hidden. Send /show to make it visible again."},
    "profile_shown": {"uz": "Profilingiz yana faol.", "ru": "Ваша анкета снова активна.", "en": "Your profile is active again."},
    "delete_confirm": {
        "uz": "⚠️ Profilingiz, matchlaringiz, Like’laringiz va murojaatlaringiz o‘chiriladi. Arxivlangan media ham Drive’dan o‘chiriladi; texnik xatoda admin qayta o‘chirish uchun navbatga qo‘yadi. Davom etasizmi?",
        "ru": "⚠️ Ваша анкета, совпадения, лайки и обращения будут удалены. Архивные медиа также будут удалены из Drive; при ошибке удаление будет поставлено в очередь. Продолжить?",
        "en": "⚠️ Your profile, matches, Likes and support tickets will be deleted. Archived media will also be deleted from Drive; failed deletions are queued for admin retry. Continue?",
    },
    "delete_yes": {"uz": "🗑 Ha, profilimni o‘chirish", "ru": "🗑 Да, удалить анкету", "en": "🗑 Yes, delete my profile"},
    "delete_cancel": {"uz": "Bekor qilish", "ru": "Отмена", "en": "Cancel"},
    "delete_cancelled": {"uz": "O‘chirish bekor qilindi. Profilingiz saqlab qolindi.", "ru": "Удаление отменено. Анкета сохранена.", "en": "Deletion cancelled. Your profile is still saved."},
    "delete_missing": {"uz": "Profil topilmadi.", "ru": "Анкета не найдена.", "en": "Profile not found."},
    "profile_deleted": {"uz": "Profilingiz va unga bog‘liq faol ma’lumotlar o‘chirildi. Qayta boshlash uchun /start.", "ru": "Анкета и связанные активные данные удалены. Чтобы начать заново, отправьте /start.", "en": "Your profile and related active data were deleted. Send /start to begin again."},
})

TEXTS.update({
    "premium_title": {"uz": "👑 <b>Love0rbit Premium</b>", "ru": "👑 <b>Love0rbit Premium</b>", "en": "👑 <b>Love0rbit Premium</b>"},
    "premium_active": {"uz": "Faol", "ru": "Активен", "en": "Active"},
    "premium_inactive": {"uz": "Faol emas", "ru": "Не активен", "en": "Inactive"},
    "premium_incognito_on": {"uz": "Yoqilgan", "ru": "Включён", "en": "On"},
    "premium_incognito_off": {"uz": "O‘chiq", "ru": "Выключен", "en": "Off"},
    "premium_status_text": {
        "uz": "Holat: {status}\nAmal qilish muddati: {expiry}\nIncognito: {incognito}\n\n",
        "ru": "Статус: {status}\nСрок действия: {expiry}\nИнкогнито: {incognito}\n\n",
        "en": "Status: {status}\nExpires: {expiry}\nIncognito: {incognito}\n\n",
    },
    "premium_features": {
        "uz": "Premium imkoniyatlari:\n• Kunlik 20 ta bepul Like chegarasisiz Like yuborish (tezlikka qarshi himoya saqlanadi).\n• 24 soatlik Boost — profilingiz qidiruvda ustuvor ko‘rsatiladi.\n• Incognito — profilingiz yangi foydalanuvchilar qidiruvida yashiriladi.\n• Obuna holati va to‘lovlar tarixini ko‘rish.",
        "ru": "Возможности Premium:\n• Like без дневного лимита в 20 отметок (защита от слишком частых действий сохраняется).\n• Boost на 24 часа — анкета получает приоритет в поиске.\n• Инкогнито — анкета скрывается из поиска новых пользователей.\n• Просмотр статуса подписки и истории платежей.",
        "en": "Premium features:\n• Likes without the free daily limit of 20 (anti-spam rate limits still apply).\n• 24-hour Boost — your profile gets priority in discovery.\n• Incognito — your profile is hidden from new discovery searches.\n• View subscription status and payment history.",
    },
    "premium_price": {
        "uz": "Narx: {price} Telegram Stars / {days} kun.\n\nTo‘lov Telegram Stars orqali amalga oshiriladi.",
        "ru": "Цена: {price} Telegram Stars / {days} дней.\n\nОплата проходит через Telegram Stars.",
        "en": "Price: {price} Telegram Stars / {days} days.\n\nPayment is processed with Telegram Stars.",
    },
    "premium_buy_button": {"uz": "⭐ {price} Stars — xarid qilish", "ru": "⭐ {price} Stars — купить", "en": "⭐ {price} Stars — purchase"},
    "premium_boost_button": {"uz": "🚀 Profilni 24 soatga ko‘tarish", "ru": "🚀 Поднять анкету на 24 часа", "en": "🚀 Boost profile for 24 hours"},
    "premium_incognito_button": {"uz": "🕶 Incognito rejimini yoqish/o‘chirish", "ru": "🕶 Включить/выключить инкогнито", "en": "🕶 Toggle Incognito mode"},
    "premium_required": {"uz": "Bu imkoniyat Premium obunachilar uchun.", "ru": "Эта возможность доступна подписчикам Premium.", "en": "This feature is available to Premium members."},
    "premium_incognito_required": {"uz": "Incognito rejimi Premium uchun.", "ru": "Режим инкогнито доступен в Premium.", "en": "Incognito mode is a Premium feature."},
    "premium_boost_success": {"uz": "Profilingiz 24 soatga yuqoriga ko‘tarildi!", "ru": "Ваша анкета поднята на 24 часа!", "en": "Your profile has been boosted for 24 hours!"},
    "premium_incognito_enabled": {"uz": "🕶 Profilingiz Premium muddati davomida boshqalarga ko‘rinmaydi.", "ru": "🕶 Ваша анкета будет скрыта на время действия Premium.", "en": "🕶 Your profile will be hidden while Premium is active."},
    "premium_incognito_disabled": {"uz": "Profilingiz qidiruvda yana ko‘rinadi.", "ru": "Ваша анкета снова видна в поиске.", "en": "Your profile is visible in discovery again."},
})

TEXTS.update({
    "settings_title": {"uz": "⚙️ <b>Sozlamalar</b>", "ru": "⚙️ <b>Настройки</b>", "en": "⚙️ <b>Settings</b>"},
    "settings_body": {
        "uz": "Til: {language}\nKerakli sozlamani quyidagi tugmalar orqali tanlang. Media arxivi faqat Google Drive ulangan va rozilik berilgan bo‘lsa ishlaydi.",
        "ru": "Язык: {language}\nВыберите нужную настройку с помощью кнопок ниже. Медиаархив работает только после подключения Google Drive и получения согласия.",
        "en": "Language: {language}\nChoose a setting using the buttons below. Media archiving works only after Google Drive is connected and consent is granted.",
    },
    "consent_saved": {"uz": "Rozilik saqlandi.", "ru": "Согласие сохранено.", "en": "Consent saved."},
    "language_invalid": {"uz": "Til tanlovi noto‘g‘ri.", "ru": "Неверный выбор языка.", "en": "Invalid language selection."},
    "like_invalid": {"uz": "Bu anketa mavjud emas.", "ru": "Эта анкета недоступна.", "en": "This profile is unavailable."},
    "profile_inactive": {"uz": "Avval profilingizni faollashtiring.", "ru": "Сначала активируйте свою анкету.", "en": "Activate your profile first."},
    "profile_blocked": {"uz": "Bu profil bilan aloqa cheklangan.", "ru": "Связь с этим профилем ограничена.", "en": "Contact with this profile is restricted."},
    "like_rate_limit": {"uz": "Juda tez Like yuboryapsiz. Biroz kuting.", "ru": "Вы отправляете Like слишком часто. Подождите немного.", "en": "You are sending Likes too quickly. Please wait."},
    "like_daily_limit": {"uz": "Kunlik 20 ta Like limiti tugadi. Premium orqali cheksiz Like oling.", "ru": "Дневной лимит в 20 Like исчерпан. Получите безлимитные Like с Premium.", "en": "Your daily limit of 20 Likes is used. Get unlimited Likes with Premium."},
    "like_sent": {"uz": "Like yuborildi ❤️", "ru": "Like отправлен ❤️", "en": "Like sent ❤️"},
    "like_match": {"uz": "🎉 <b>Bu o‘zaro match!</b> Endi Suhbatlar bo‘limidan yozishingiz mumkin.", "ru": "🎉 <b>Это взаимный match!</b> Теперь можно написать в разделе «Сообщения».", "en": "🎉 <b>It's a mutual match!</b> You can now message from the Chats section."},
    "skip_done": {"uz": "O‘tkazildi", "ru": "Пропущено", "en": "Skipped"},
    "block_done": {"uz": "Foydalanuvchi bloklandi.", "ru": "Пользователь заблокирован.", "en": "User blocked."},
    "invoice_title": {"uz": "Love0rbit Premium", "ru": "Love0rbit Premium", "en": "Love0rbit Premium"},
    "invoice_description": {"uz": "{days} kunlik Premium obunasi", "ru": "Подписка Premium на {days} дней", "en": "{days}-day Premium subscription"},
    "invoice_label": {"uz": "Premium {days} kun", "ru": "Premium на {days} дней", "en": "Premium for {days} days"},
    "payment_success": {"uz": "🎉 Premium faollashtirildi! Amal qilish muddati: {expiry}", "ru": "🎉 Premium активирован! Срок действия до: {expiry}", "en": "🎉 Premium activated! Expires: {expiry}"},
})

TEXTS.update({
    "payment_invalid": {
        "uz": "To‘lov ma’lumotlari noto‘g‘ri. Qayta urinib ko‘ring.",
        "ru": "Данные платежа неверны. Попробуйте ещё раз.",
        "en": "Payment details are invalid. Please try again.",
    },
    "payment_review": {
        "uz": "To‘lov qabul qilindi, lekin obunani tekshirish uchun yordam xizmatiga murojaat qiling.",
        "ru": "Платёж получен, но для проверки подписки обратитесь в поддержку.",
        "en": "Payment was received, but please contact support to verify the subscription.",
    },
})

TEXTS.update({
    "media_archive_off": {
        "uz": "Google Drive media arxivi hali administrator tomonidan sozlanmagan yoki o‘chiq. Hozircha fayllaringiz Drive’ga arxivlanmaydi. Ulangandan keyin bu sahifada rozilik berishingiz yoki rad etishingiz mumkin.",
        "ru": "Медиаархив Google Drive ещё не настроен администратором или отключён. Пока ваши файлы не архивируются на Drive. После подключения вы сможете дать или отозвать согласие на этой странице.",
        "en": "The Google Drive media archive has not been configured by the administrator or is disabled. Your files are not being archived to Drive yet. After setup, you can grant or withdraw consent on this page.",
    },
    "consent_saved": {
        "uz": "Rozilik saqlandi.",
        "ru": "Согласие сохранено.",
        "en": "Consent saved.",
    },
    "consent_registered": {
        "uz": "Roziligingiz saqlandi.",
        "ru": "Ваше согласие сохранено.",
        "en": "Your consent has been saved.",
    },
    "media_choice_saved": {
        "uz": "Tanlovingiz saqlandi.",
        "ru": "Ваш выбор сохранён.",
        "en": "Your choice has been saved.",
    },
    "media_choice_saved_deleted": {
        "uz": "Rozilik bekor qilindi. Oldingi arxiv fayllari o‘chirildi yoki o‘chirish navbatiga qo‘yildi.",
        "ru": "Согласие отозвано. Ранее архивированные файлы удалены или поставлены в очередь на удаление.",
        "en": "Consent was revoked. Previously archived files were deleted or queued for deletion.",
    },
    "media_consent_register": {
        "uz": "Avval ro‘yxatdan o‘ting.",
        "ru": "Сначала зарегистрируйтесь.",
        "en": "Please register first.",
    },
    "media_choice_invalid": {
        "uz": "Noto‘g‘ri tanlov.",
        "ru": "Неверный выбор.",
        "en": "Invalid choice.",
    },
    "incoming_like_missing": {
        "uz": "Bu Like endi mavjud emas.",
        "ru": "Этот Like больше недоступен.",
        "en": "This Like is no longer available.",
    },
    "incoming_like_blocked": {
        "uz": "Bu profilga kirish cheklangan.",
        "ru": "Доступ к этому профилю ограничен.",
        "en": "Access to this profile is restricted.",
    },
    "profile_missing": {
        "uz": "Profil mavjud emas.",
        "ru": "Анкета недоступна.",
        "en": "Profile is unavailable.",
    },
    "match_missing": {
        "uz": "Match topilmadi.",
        "ru": "Совпадение не найдено.",
        "en": "Match not found.",
    },
    "block_invalid": {
        "uz": "Noto‘g‘ri profil.",
        "ru": "Неверный профиль.",
        "en": "Invalid profile.",
    },
    "mydata_missing": {
        "uz": "Sizda saqlangan profil topilmadi.",
        "ru": "Сохранённая анкета не найдена.",
        "en": "No saved profile was found.",
    },
    "fallback": {
        "uz": "Menyudan kerakli bo‘limni tanlang yoki /start buyrug‘ini yuboring.",
        "ru": "Выберите нужный раздел в меню или отправьте команду /start.",
        "en": "Choose an option from the menu or send /start.",
    },
})

TEXTS.update({
    "open_match_hint": {
        "uz": "💬 {name} bilan suhbatni boshlash uchun «Suhbatlar» bo‘limini tanlang.",
        "ru": "💬 Чтобы начать переписку с {name}, выберите раздел «Чаты».",
        "en": "💬 To start chatting with {name}, open the Chats section.",
    },
    "cancelled": {
        "uz": "Amal bekor qilindi.",
        "ru": "Действие отменено.",
        "en": "Action cancelled.",
    },
    "photo_edit_invalid": {
        "uz": "Rasm yuboring yoki /removephoto buyrug‘ini yozing.",
        "ru": "Отправьте фото или используйте команду /removephoto.",
        "en": "Send a photo or use /removephoto.",
    },
})

TEXTS.update({
    "new_chat_message": {
        "uz": "💌 Sizga yangi xabar:",
        "ru": "💌 Вам новое сообщение:",
        "en": "💌 You have a new message:",
    },
    "support_reply_title": {
        "uz": "💬 <b>Love0rbit yordam xizmati:</b>",
        "ru": "💬 <b>Служба поддержки Love0rbit:</b>",
        "en": "💬 <b>Love0rbit support:</b>",
    },
    "support_reply_media_title": {
        "uz": "💬 <b>Love0rbit yordam xizmatidan javob:</b>",
        "ru": "💬 <b>Ответ службы поддержки Love0rbit:</b>",
        "en": "💬 <b>Reply from Love0rbit support:</b>",
    },
})

TEXTS.update({
    "profile_pending_review": {
        "uz": "✅ Anketangiz yuborildi. Xavfsizlik uchun moderator tekshiruvidan so‘ng boshqa foydalanuvchilarga ko‘rinadi. Tasdiq kelgach xabar beramiz.",
        "ru": "✅ Анкета отправлена. Для безопасности она станет видна другим пользователям после проверки модератором. Мы сообщим, когда она будет одобрена.",
        "en": "✅ Your profile was submitted. For safety, it will become visible to others after moderator review. We will notify you when it is approved.",
    },
    "profile_pending_blocked": {
        "uz": "Anketangiz moderator tekshiruvida. Tasdiqlangandan keyin Like yuborishingiz mumkin.",
        "ru": "Ваша анкета ожидает проверки модератором. Ставить Like можно будет после одобрения.",
        "en": "Your profile is awaiting moderator review. You can send Likes after approval.",
    },
    "profile_approved_notice": {
        "uz": "🎉 Anketangiz moderator tomonidan tasdiqlandi. Endi boshqa profillarga ko‘rinishingiz mumkin.",
        "ru": "🎉 Ваша анкета одобрена модератором. Теперь она видна другим пользователям.",
        "en": "🎉 Your profile has been approved by a moderator and is now visible to others.",
    },
    "profile_rejected_notice": {
        "uz": "Anketangiz hozircha tasdiqlanmadi. Iltimos, profil matni yoki suratini tahrirlang va qayta tekshiruvga yuboring.",
        "ru": "Анкета пока не одобрена. Измените описание или фото профиля и отправьте её на повторную проверку.",
        "en": "Your profile was not approved. Please edit your bio or photo and submit it for review again.",
    },
    "profile_review_status": {
        "uz": "Holat: {status}",
        "ru": "Статус: {status}",
        "en": "Status: {status}",
    },
    "profile_review_pending_label": {"uz": "Moderator tekshiruvida", "ru": "На проверке", "en": "Pending review"},
    "profile_review_rejected_label": {"uz": "Qayta tahrirlash kerak", "ru": "Нужно исправить", "en": "Needs edits"},
    "profile_review_approved_label": {"uz": "Tasdiqlangan", "ru": "Одобрена", "en": "Approved"},
})

TEXTS.update({
    "edit_gender_button": {"uz": "⚧ Jins", "ru": "⚧ Пол", "en": "⚧ Gender"},
    "edit_preference_button": {"uz": "💞 Kim bilan tanishish", "ru": "💞 Кого ищу", "en": "💞 Who I want to meet"},
    "edit_gender_prompt": {"uz": "Jinsingizni tanlang:", "ru": "Выберите свой пол:", "en": "Choose your gender:"},
    "edit_preference_prompt": {"uz": "Kim bilan tanishmoqchisiz?", "ru": "С кем вы хотите познакомиться?", "en": "Who would you like to meet?"},
})

GENDER_CHOICES = {
    "uz": ("Erkak", "Ayol"),
    "ru": ("Мужчина", "Женщина"),
    "en": ("Male", "Female"),
}
PREFERENCE_CHOICES = {
    "uz": ("Erkak", "Ayol", "Farqi yo‘q"),
    "ru": ("Мужчина", "Женщина", "Неважно"),
    "en": ("Male", "Female", "No preference"),
}


def tr(lang: str, key: str, **values) -> str:
    entry = TEXTS.get(key)
    if not entry:
        return key
    template = entry.get(lang, entry["uz"])
    return template.format(**values)


def gender_choices(lang: str) -> tuple[str, str]:
    return GENDER_CHOICES.get(lang, GENDER_CHOICES["uz"])


def preference_choices(lang: str) -> tuple[str, str, str]:
    return PREFERENCE_CHOICES.get(lang, PREFERENCE_CHOICES["uz"])


def gender_from_label(lang: str, label: str) -> str | None:
    labels = gender_choices(lang)
    return "Erkak" if label == labels[0] else "Ayol" if label == labels[1] else None


def preference_from_label(lang: str, label: str) -> str | None:
    labels = preference_choices(lang)
    return {"Erkak": "Erkak", "Ayol": "Ayol", "Farqi yo‘q": "all"}.get(
        "Erkak" if label == labels[0] else "Ayol" if label == labels[1] else "Farqi yo‘q" if label == labels[2] else ""
    )
