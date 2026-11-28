# BIRINCHI

**O‘zbekcha: shaxsiy kompyuterini boshqara oladigan, to‘liq mahalliy va bepul ovozli AI yordamchisi.**

BIRINCHI kompyuteringizda ishlaydi, **“Hey Birinchi”** so‘zini kutadi, o‘zbek, ingliz va rus
tillaridagi buyruqlarni tushunadi, javoblarni oflayn ovoz bilan ayboladi va ruxsat etilgan
kompyuter amallarini bajaradi. Tizimga kirganda o‘z-o‘zidan ishga tushadi, xotira va suhbat
tarixini SQLite’da saqlaydi hamda pullik API talab qilmaydi.

> Halol cheklov: yordamchi kompyuter yoqilgan va foydalanuvchi sessiyasi ishlayotganda
> tinglaydi. To‘liq o‘chirilgan yoki zamonaviy uyqu (S3/s2idle) holatida tinglay olmaydi.
> Batafsil: [docs/hardware.md](docs/hardware.md).

## Asosiy xususiyatlar

- **O‘zbek tili birinchi o‘rinda:** interfeys, suhbat va buyruqlar o‘zbekcha; ingliz va rus
  tillari ham qo‘llab-quvvatlanadi. Sozlamalardan tilni o‘zgartirsangiz, interfeys darhol
  qayta tarjima qilinadi.
- **Ovoz kanali:** `arecord` → faster-whisper → qoidalar asosida marshrutlash → Ollama →
  Piper TTS (offlayn `spd-say` zaxira varianti bilan). Gapirayotganda ovoz bilan to‘xtatish
  (barge-in) mavjud.
- **AI miyasi:** mahalliy Ollama modeli (`qwen2.5:3b-instruct`). Model faqat ruxsat etilgan
  vosita nomi va argumentlarini tanlaydi; u yozgan matn to‘g‘ridan-to‘g‘ri shell’da
  bajarilmaydi.
- **Kompyuter boshqaruvchi:** ilovalar, fayllar, brauzer, tizim ma’lumotlari, ovoz/
  yorqinlik, quvvat amallari va faqat oq ro‘yxatdagi terminal buyruqlari.
- **Xotira:** afzalliklar, faktlar, vazifalar, tezkor buyruqlar, statistika va audit jurnali
  SQLite’da saqlanadi.
- **Xavfsizlik:** yo‘l sandbox’i, maxfiy fayllar taqiqi, faqat qayta tiklanadigan `gio trash`,
  xavfli/quvvat amallari uchun tasdiqlash va maxfiy ma’lumotlarni yashirish.
- **Interfeys:** original PySide6 “nebula” ko‘rinishi, animatsion vizualizator, telemetriya,
  suhbat paneli, sozlamalar va tizim lagankasi (tray).
- **Avtoishga tushirish:** systemd **foydalanuvchi** servisi; Ollama ham birga ishga tushadi.

## Tez boshlash (Ubuntu)

```bash
git clone https://github.com/heddleka/birinchi.git
cd birinchi
./install.sh
```

O‘rnatuvchi mavjud `config.json` faylini saqlaydi, izolyatsiyalangan `.venv` yaratadi,
kerakli kutubxonalar va Piper ovozlarini yuklaydi. `sudo` talab qilmaydi.

Ollama’ni o‘rnating (ikki usuldan biri):

```bash
# sudo bor bo‘lsa:
curl -fsSL https://ollama.com/install.sh | sh

# sudo bo‘lmasa (~/.local ichiga):
BIRINCHI_INSTALL_OLLAMA=1 ./install.sh
export PATH="$HOME/.local/bin:$PATH"
```

Keyin model serverini ishga tushirib, modelni bir marta yuklang:

```bash
ollama serve &
ollama pull qwen2.5:3b-instruct
```

Ishga tushirish:

```bash
./run.sh                      # ish stoli interfeysi
./run.sh daemon               # ovozsiz fon jarayoni
./run.sh startup enable       # yordamchi + Ollama avtomatik ishga tushadi
./run.sh diagnose             # muhit tekshiruvi
```

## Qanday foydalanish

**“Hey Birinchi”** deb ayting, keyin buyruq bering. Javob ovoz chiqarib aytiladi va
interfeysda ko‘rsatiladi. Buyruqni yozib ham yuborishingiz mumkin.

| Ayting | Amal |
|---|---|
| `open firefox` / `open the file manager` | Ruxsat etilgan ilovani ochadi |
| `close firefox` | Ilovani yopadi (tasdiqlash so‘raydi) |
| `search the web for python tips` | Brauzerda qidiruv ochadi |
| `find file report` | Ruxsat etilgan papkalarda fayl qidiradi |
| `read file ~/notes/todo.md` | UTF-8 matn faylini o‘qiydi |
| `set volume to 40` / `set brightness to 70` | Ovoz / ekran yorqinligini sozlaydi |
| `show cpu usage` / `what is my battery status` | Tizim ma’lumotlari |
| `remember that I prefer tea` / `show my memories` | Doimiy xotira |
| `add a task to call the dentist` / `list my tasks` | Vazifalar |
| `git status` | Faqat o‘qish uchun repository holati |
| `eshitishni to‘xtat` / `eshitishni davom ettir` | Mikrofonni pauza/davom ettirish |
| `Birinchi, uxlash rejimi` → `ha` | Himoyalangan quvvat amalini tasdiqlash |

To‘liq ro‘yxat: [docs/commands.md](docs/commands.md). GitHub’ga nashr qilish:
[docs/github.md](docs/github.md).

## Tuzilma

```text
main.py              CLI: ui, daemon, status, diagnose, startup, tests
config.py            JSON sozlama + BIRINCHI_* muhit o‘zgaruvchilari
core/                Ollama, marshrutlash, rejalashtirish, xavfsizlik, yordamchi
voice/               ovoz manbalari, VAD, uyg‘otish so‘zi, STT, TTS, pipeline
computer/            ilovalar, fayllar, brauzer, tizim, terminal
memory/              SQLite ma’lumotlar bazasi va xotira menejeri
interface/           PySide6 oyna, animatsion komponentlar, i18n, sozlamalar
skills/              qidiruv, mahsuldorlik, kodlash
services/            avtoishga tushirish, sog‘liq monitoringi
scripts/             o‘rnatish, ovoz yuklash, Ollama, muhit tekshiruvi
tests/               apparat bilan ishlamaydigan 79 ta test
docs/                o‘rnatish, arxitektura, buyruqlar, xavfsizlik, nosozliklar
```

## Xavfsizlik va maxfiylik

- Mikrofon ovozi **mahalliy** qayta ishlanadi va yuklanmaydi. Ovoz yozuvlari saqlanmaydi.
- Faqat aniq vosita chaqiruvlari bajariladi. Model vosita nomi va argumentlarini tanlaydi;
  qoidalar va `core/security.py` ularni dastlab tekshiradi.
- Terminal faqat o‘qishga mo‘ljallangan buyruqlar oq ro‘yxati bilan cheklangan.
- Yo‘llar `allowed_roots` ichida (standart: uy papkasi); SSH kalitlari va `.env` kabi
  maxfiy fayllar taqiqlanadi. O‘chirish faqat qayta tiklanadigan Trash orqali.
- Qayta yuklash/o‘chirish va xavfli harakatlar uchun tasdiqlash 60 soniya ichida talab qilinadi.

Batafsil: [docs/security.md](docs/security.md).

## Sozlash

Sozlamalar `~/.config/birinchi/config.json` da. `BIRINCHI_MODEL`, `BIRINCHI_LANGUAGE`,
`BIRINCHI_WAKE_PHRASE`, `BIRINCHI_AUDIO_BACKEND`, `BIRINCHI_TTS_VOICE` kabi muhit
o‘zgaruvchilari fayl qiymatlarini vaqtincha o‘zgartiradi. Interfeysdagi **SOZLAMALAR**
tugmasi ham shu sozlamalarni xavfsiz tahrirlaydi.

## Testlar

```bash
.venv/bin/python -m pytest
# yoki
./run.sh tests
```

Apparatga bog‘liq qismlar testlarda soxtalashtirilgan; haqiqiy qurilmalar `./run.sh diagnose`
bilan tekshiriladi.

## Ma’lum cheklovlar

- Piper’da o‘zbek ovozi yo‘q; o‘zbek javoblari rus ovozi yoki mavjud bo‘lsa `spd-say`
  orqali aytiladi. Ovozni tanib olish faster-whisper orqali o‘zbekchada ishlaydi.
- Ushbu kompyuterda RTX 2050 mavjud, ammo NVIDIA drayveri yo‘q, shuning uchun hisoblash
  CPU’da int8 bilan bajariladi.
- Oynaga o‘tish uchun `wmctrl` yoki `xdotool` kerak (`sudo apt install wmctrl`).
- To‘liq o‘chirish yoki uyqu holatidan ovoz bilan uyg‘otish ushbu apparatda imkonsiz.
- Ollama o‘chirilganda ham asosiy kompyuter buyruqlari ishlaydi, suhbat javobi esa
  halol tarzda cheklovni aytadi.

## Litsenziya

MIT — [LICENSE](LICENSE). BIRINCHI logotipi va vizualizatori original asar bo‘lib,
hech qanday mualliflik huquqi bilan himoyalangan yordamchi yoki film mulkidan olingan emas.
