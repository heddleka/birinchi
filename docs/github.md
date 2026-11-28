# GitHub’ga ulanish (O‘zbekcha)

Loyiha lokal commitlar bilan tayyor. `heddleka` akkaunti mavjud, lekin eski saqlangan
token **401 Bad credentials** qaytargan. Nashr qilish uchun **repo** huquqiga ega yangi
token kerak.

## 1. Yangi token yaratish

GitHub → **Settings → Developer settings → Personal access tokens → Tokens (classic)**
→ *Generate new token (classic)*:

- Note: `birinchi-local-publish`
- Expiration: o‘zingiz belgilang
- Scope: faqat **repo** (barcha bo‘limlari) yetarli

Tokenni hech qayerda saqlamang va chatga yubormang.

## 2. Tokenni git credential store’ga qo‘yish

`gh` o‘rnatilgan bo‘lsa, eng osoni:

```bash
gh auth login        # GitHub.com → HTTPS → tokenni yopiq tarzda kiriting
```

`gh` bo‘lmasa (bu kompyuterda shunday), tokenni terminalda yashirin kiritib saqlang:

```bash
read -rs -p 'GitHub PAT: ' TOKEN; echo
printf 'protocol=https\nhost=github.com\nusername=heddleka\npassword=%s\n\n' "$TOKEN" \
  | git credential approve
unset TOKEN
```

Eski yozuv o‘rniga yangisi saqlanadi (`credential.helper=store`, fayl `~/.git-credentials`,
huquqlari 600 bo‘lishi kerak).

Tekshirish (token ochiq ko‘rinmaydi):

```bash
printf 'protocol=https\nhost=github.com\n\n' | git credential fill \
  | grep '^username='
```

## 3. Nashr qilish

```bash
./scripts/publish_github.sh birinchi
```

Skript:

1. saqlangan token bilan foydalanuvchini tekshiradi (`heddleka` bo‘lishi shart);
2. `heddleka/birinchi` repositories yo‘q bo‘lsa yaratadi;
3. `origin` ni o‘rnatadi va `main` branch’ni push qiladi;
4. tokenni na ekranga chiqaradi, na loyiha fayllariga yozadi.

Agar repository allaqachon bor bo‘lsa, skript uni qayta yaratmaydi, faqat push qiladi.

## English summary

Create a classic GitHub PAT with `repo` scope, store it with `gh auth login` or
`git credential approve`, then run `./scripts/publish_github.sh birinchi`.
The script validates the account, creates the repository if needed and pushes `main`.
