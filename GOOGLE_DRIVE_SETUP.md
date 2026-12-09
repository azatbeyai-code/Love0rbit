# Google Drive’ni LoveOrbit’ga ulash

Bu yo‘riqnoma Google Drive’ni media arxivi va ixtiyoriy ma’lumotlar bazasi zaxirasi sifatida ulash uchun. **Client secret va refresh tokenni hech qachon Telegram chatiga yubormang yoki GitHub’ga commit qilmang.** Ularni faqat FadeHost Environment Variables bo‘limiga kiriting.

## 1. Google Drive API’ni yoqish

1. Google Cloud Console’ga kiring: https://console.cloud.google.com/
2. Yangi loyiha yarating, masalan LoveOrbit.
3. APIs & Services → Library bo‘limidan Google Drive API’ni topib, Enable bosing.
4. Google Auth Platform / OAuth consent screen bo‘limida ilova nomini LoveOrbit deb kiriting va o‘zingizning Google hisobingizni test foydalanuvchisi sifatida qo‘shing.
5. OAuth ilovasini shaxsiy foydalanish uchun production holatiga chiqaring. Testing holatidagi ayrim OAuth refresh tokenlar 7 kundan keyin tugashi mumkin.

## 2. OAuth Client yaratish

1. APIs & Services → Credentials → Create Credentials → OAuth client ID.
2. Application type sifatida Web application tanlang.
3. Authorized redirect URI sifatida quyidagini qo‘shing:  
   https://developers.google.com/oauthplayground
4. Client ID va Client Secret qiymatlarini xavfsiz joyga yozib oling.

## 3. Refresh token olish

1. Google OAuth Playground’ni oching: https://developers.google.com/oauthplayground/
2. Sozlamalardan Use your own OAuth credentials ni yoqing.
3. Yuqoridagi Client ID va Client Secret’ni kiriting.
4. Scope maydoniga quyidagini yozing:  
   https://www.googleapis.com/auth/drive.file
5. Authorize APIs tugmasini bosing va LoveOrbit arxivi uchun ishlatmoqchi bo‘lgan Google hisobingiz bilan ruxsat bering.
6. Exchange authorization code for tokens tugmasini bosing.
7. Javobdan Refresh token ni oling. Uni hech kimga yubormang.

LoveOrbit drive.file scope’dan foydalanadi: bot o‘zi yaratgan yoki foydalanuvchi unga ochgan fayllar bilan ishlaydi. Bot yangi LoveOrbit papkasini o‘zi yaratadi. Shu sababli GOOGLE_DRIVE_ROOT_FOLDER_ID ni bo‘sh qoldirish tavsiya etiladi.

## 4. FadeHost Environment Variables

FadeHost’dagi LoveOrbit servisining Environment Variables bo‘limiga quyidagilarni qo‘shing:

- ADMIN_IDS=8501495238
- MEDIA_ARCHIVE_ENABLED=true
- GOOGLE_DRIVE_CLIENT_ID=...
- GOOGLE_DRIVE_CLIENT_SECRET=...
- GOOGLE_DRIVE_REFRESH_TOKEN=...
- GOOGLE_DRIVE_ROOT_FOLDER_ID= (bo‘sh qoldiring)
- AUTO_BACKUP_ENABLED=true
- BACKUP_INTERVAL_HOURS=24
- BACKUP_RETENTION_COUNT=14

BOT_TOKEN va DB_PATH kabi mavjud sozlamalarni o‘chirib yubormang. Agar ADMIN_IDS allaqachon mavjud bo‘lsa, eski qiymatni 8501495238 bilan almashtiring. So‘ng servisni qayta deploy/restart qiling.

## 5. Ulanishni tekshirish

Telegram’da botning asosiy menyusidagi 🛠 Admin panel → ☁️ Google Drive holati bo‘limini oching. `/drive_status` buyrug‘i ham zaxira usul sifatida qoladi. Muvaffaqiyatli bo‘lsa:
- OAuth sozlamalari to‘liq deb ko‘rsatiladi.
- Google Drive API bilan aloqa muvaffaqiyatli deb chiqadi.
- LoveOrbit asosiy papkasi yaratiladi yoki topiladi.

Keyin /admin menyusidan media arxivini, zaxira nusxalarini va boshqa boshqaruvlarni tekshirishingiz mumkin.

## 6. Foydalanuvchi roziligi va fayl cheklovi

Arxiv yoqilgach, foydalanuvchilardan media saqlash uchun alohida rozilik so‘raladi. Rozilik ixtiyoriy. Chatdagi media faqat ikkala suhbatdosh ham rozilik berganida arxivlanadi. Foydalanuvchi bot menyusidagi ⚙️ Sozlamalar → 🗂 Media arxivi roziligi orqali rozilik berishi yoki uni bekor qilishi mumkin. `/media_consent` buyrug‘i ham zaxira usul sifatida qoladi. OAuth Client Secret va Refresh Token hech qachon foydalanuvchi roziligi oynasiga kiritilmaydi; ular faqat FadeHost Environment Variables’da saqlanadi.

Telegram Cloud Bot API faylni yuklab olishni taxminan 20 MB bilan cheklaydi; LoveOrbit arxiv uchun xavfsizlik chegarasini 19 MiB qilib qo‘ygan. Kattaroq fayllar bot orqali suhbatdoshga uzatilishi mumkin, lekin Drive arxiviga yuklanmasligi mumkin.

Fayllar Google Drive’da shaxsiy saqlanadi; bot ommaviy ulashish ruxsatini bermaydi. Media fayllar FadeHost diskida doimiy saqlanmaydi — upload vaqtida xotirada qayta ishlanadi.

## 7. Google Drive xotirasi

Fayllar siz OAuth orqali ruxsat bergan Google hisobining Drive xotirasidan foydalanadi. Google hisobidagi bo‘sh joy tugasa, yangi media yoki backup yuklanmaydi. Google Drive xotirasi Gmail va Google Photos bilan umumiy hisoblanishi mumkin.

## 8. iCloud haqida

iCloud Drive Google Drive kabi oddiy server-side REST upload API taqdim etmaydi. Apple CloudKit orqali alohida ilova konteyneriga asset saqlash mumkin, lekin bu iCloud Drive papkasiga fayl tashlash bilan bir xil emas. Telegram bot uchun Google Drive integratsiyasi soddaroq va boshqarish osonroq.
