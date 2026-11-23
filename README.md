# Ombor POS

Kassa va ombor tizimi — brauzerda ishlaydi. Do'kon egasi savdoni,
qoldiqlarni, qarzlarni va xodimlarni bitta joydan boshqaradi; kassir
esa tovar sotadi, chek chop etadi va nasiya yozadi.

## Texnologiyalar

| Qatlam | Nima ishlatilgan |
|---|---|
| Backend | FastAPI, SQLAlchemy 2 (async), PostgreSQL 16, Alembic |
| Xavfsizlik | JWT (access + refresh rotation), argon2 |
| Frontend | React 18, Vite, MUI 6, TanStack Query, Zustand, Recharts |
| Til | o'zbekcha / ruscha (i18next) |
| Infra | Docker Compose, nginx |

## Ishga tushirish

```bash
docker compose up -d --build

# Namoyish uchun ma'lumot: do'kon, 28 tovar, 206 chek, xodim
docker exec ombor_backend python scripts/seed.py
```

| Manzil | Nima |
|---|---|
| http://localhost:8081 | Ilova |
| http://localhost:8003/docs | Swagger (API hujjati) |
| localhost:5435 | PostgreSQL |

**Demo hisob:** `demo@ombor.uz` / `demo1234`

> 80 va 8080 portlar bu mashinada boshqa loyihalar (`epmos_v2_nginx`,
> `royd_nginx`) tomonidan band, shuning uchun Ombor 8081 da turadi.
> O'zgartirish kerak bo'lsa — `docker-compose.yml` dagi `nginx.ports`.

## Imkoniyatlar

**Savdo**
- Kassa: shtrix-kod skaneri, mahalliy qidiruv, sevimli tovarlar, savatni
  chetga qo'yish, satr va chek chegirmasi, narxni o'zgartirish
- Qidiruv satriga «3 ruchka» yozib Enter — tovar savatga 3 dona tushadi
  (ovozli qidiruv bilan bir xil mantiq: miqdor, imlo xatosi, tanlash oynasi)
- Ovozli qidiruv (o'zbek / rus): «uchta qizil chiqilloq ruchka» → savatga
  3 dona; bir nechta o'xshash tovar bo'lsa — tezkor tanlash oynasi.
  Mikrofon tugmasi yoki F2 ni bosib turish. Chrome/Edge, internet va
  HTTPS (yoki localhost) kerak
- Ro'yxatni aytish: «ikkita ruchka, uchta katak daftar va bitta
  o'chirg'ich» — aniq topilganlar savatga birdaniga tushadi, qolganlari
  aniqlashtirish oynasida bir bosishda tanlanadi. Alohida tugma yoki F4
- To'lov: naqd (qaytim bilan), karta, o'tkazma, nasiya, aralash
- Chek chop etish (58/80 mm printer formati)
- Savdo tarixi, chekni bekor qilish (qoldiq qaytariladi)
- Qarzlar: mijozlar bo'yicha jamlanma, to'lovlar, qo'lda qarz yozish
- Qaytarishlar: chek bo'yicha yoki cheksiz
- Onlayn buyurtmalar va ochiq do'kon sahifasi

**Ombor**
- Tovarlar, kategoriyalar, ulgurji narx, kasrli miqdor
- Batafsil tasnif (sinonimlar, ruscha nomi): qidiruv nom va tasnif
  bo'yicha, kirill/lotin farqiga va imlo xatosiga chidamli (pg_trgm)
- Kirim: o'rtacha tortilgan tannarx, yetkazib beruvchiga qarz
- Hisobdan chiqarish (sabab bo'yicha), inventarizatsiya (qoralama →
  tasdiqlash)
- Shtrix-kod yorliqlarini chop etish, ichki EAN-13 kod berish
- Excel'dan import / eksport (tekshiruv rejimi bilan)

**Moliya va hisobot**
- Statistika: davr bo'yicha ko'rsatkichlar, grafik, to'lov turlari,
  kategoriyalar, xodimlar, top tovarlar
- Xarajatlar va turkumlar, mijozlar, yetkazib beruvchilar

**Tizim**
- 21 ta ruxsat, xodim kirish kaliti (`OX-XXXX-XXXX-XXXX-XXXX`),
  qurilmalar chegarasi
- Uch mavzu (qorong'u / yorug' / tun), ikki til
- Bepul va premium rejalar, sinov muddati

## Loyiha tuzilishi

```
backend/
  app/
    core/          config, security, jwt, permissions
    db/            base_class, session, base (modellar ro'yxati)
    models/        31 jadval — store, user, catalog, sale, stock, ...
    schemas/       Pydantic sxemalari
    services/      biznes mantiq (sales, stock, stats, auth, ...)
    api/v1/        endpointlar
  alembic/         migratsiyalar
  scripts/seed.py  namoyish ma'lumoti
frontend/
  src/
    api/           HTTP mijoz va chaqiruvlar
    components/    common, sale, catalog, docs
    layouts/       AppLayout, AuthLayout
    pages/         21 ta ekran
    store/         auth, ui, cart (zustand)
    i18n/          uz.json, ru.json
    theme.js       dizayn tizimi
nginx/             bitta kirish nuqtasi
```

## Muhim qarorlar

**Do'konlar bir jadvalda ajratiladi (`store_id`).** Alohida baza yoki
sxema emas: do'konlar soni ko'p, ma'lumoti kichik. `store_id` hech
qachon URL yoki tanadan olinmaydi — u tokendan chiqadi, shuning uchun
"boshqa do'konning tovarini so'rash" degan hujum turi mavjud emas.

**Summalarni faqat server hisoblaydi.** Kassadan kelgan `total` ga
umuman qaralmaydi — aks holda narxni o'zgartirib yuborish uchun ochiq
eshik bo'lardi.

**Hujjat o'chirilmaydi, bekor qilinadi.** Chek raqamlari uzluksiz
bo'lishi kerak; bekor qilinganda qoldiqlar teskarisiga qaytariladi.

**Idempotent sotuv.** Kassa har savat uchun `client_tx_id` yuboradi.
Tarmoq uzilib so'rov takrorlansa, ikkinchi chek yaratilmaydi — server
birinchisini qaytaradi.

**Tannarx — o'rtacha tortilgan.** Kirimda `(eski_qoldiq × eski_tannarx +
kelgan × yangi_narx) / jami`. "Oxirgi kirim narxi" varianti 100 dona
arzon tovar ustiga 1 dona qimmat kelganda foyda hisobotini buzardi.

**Foyda sotuv paytida qotiriladi.** Keyin tannarx o'zgarsa, o'tgan
oyning foydasi o'zgarib ketmasligi kerak.

## Ishlab chiqish

```bash
# Backend
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt
DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5434/ombor" \
  .venv/bin/uvicorn app.main:app --reload --port 8010

# Frontend (API'ni 8010 ga proksilaydi — vite.config.js)
cd frontend && npm install && npm run dev   # http://localhost:5174
```

**Migratsiya:**

```bash
docker exec ombor_backend alembic revision --autogenerate -m "izoh"
docker exec ombor_backend alembic upgrade head
```

## Production'ga chiqarishdan oldin

- `backend/.env` da `SECRET_KEY` ni almashtiring: `openssl rand -hex 32`
- `COOKIE_SECURE=True` va `COOKIE_SAMESITE=none` (https ortida)
- `SMTP_*` ni to'ldiring — aks holda tasdiqlash kodlari faqat konteyner
  logiga yoziladi
- `BACKEND_CORS_ORIGINS` ga haqiqiy domenni qo'shing
- Postgres portini (`5434`) tashqariga ochiq qoldirmang
