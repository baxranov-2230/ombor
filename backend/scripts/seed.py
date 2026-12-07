"""
Namoyish uchun ma'lumot: do'kon, xodim, kategoriyalar, tovarlar va savdo.

Ishga tushirish:
    docker exec ombor_backend python scripts/seed.py
    docker exec ombor_backend python scripts/seed.py --reset   # noldan

Demo do'kon — xo'jalik mollari (xozmak) turida. Asosiy admin alohida
hisob (`ADMIN_EMAIL`): u faqat boshqaruv panelini ko'radi — do'kon ochadi,
bloklaydi, o'chiradi va to'lovlarni belgilaydi.

Skript IDEMPOTENT: qayta ishga tushirilsa, mavjud do'konni topadi va
ikkinchi nusxa yaratmaydi. Shu tufayli uni xavfsiz qayta chaqirish
mumkin — masalan, yangi tovarlar qo'shilgandan keyin.
"""

import asyncio
import random
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.permissions import default_permissions  # noqa: E402
from app.core.store_types import UNITS  # noqa: E402
from app.core.security import (  # noqa: E402
    generate_access_key,
    generate_referral_code,
    get_password_hash,
)

# Barcha modellarni ro'yxatdan o'tkazadi. Aynan shu import kerak:
# `Sale.order_id` → `orders` jadvaliga ishora qiladi, va u modeli
# import qilinmagan bo'lsa SQLAlchemy bog'lanishni hal qila olmaydi.
from app.db import base  # noqa: E402,F401
from app.db.session import SessionLocal  # noqa: E402
from app.models.catalog import Category, Product  # noqa: E402
from app.models.finance import Expense, ExpenseCategory  # noqa: E402
from app.models.partner import Customer, Supplier  # noqa: E402
from app.models.sale import Sale, SaleItem  # noqa: E402
from app.models.store import Store  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.stores import add_type_categories  # noqa: E402

DEMO_EMAIL = "demo@ombor.uz"
DEMO_PASSWORD = "demo1234"
# Asosiy admin: do'konlarni ochadi, bloklaydi, to'lovlarni belgilaydi.
# Kassa va tovar bo'limlarini ko'rmaydi.
ADMIN_EMAIL = "admin@ombor.uz"
ADMIN_PASSWORD = "admin1234"
# Asosiy do'kon turi: xo'jalik mollari (xozmak). Kategoriyalar shu
# turdan olinadi — `app/core/store_types.py`.
DEMO_STORE_TYPE = "household"

# (kategoriya, nom, tannarx, sotuv narxi, qoldiq, birlik, tasnif)
# Tasnif — xalqona nomlar va ruscha variantlar: kassadagi (ovozli)
# qidiruv shular bo'yicha ham topadi.
PRODUCTS = [
    # Idish-tovoq
    ("Idish-tovoq", "Likopcha chinni 20 sm", 12000, 18000, 60, "dona", "likopcha, tarelka, тарелка"),
    ("Idish-tovoq", "Piyola chinni", 6000, 9000, 120, "dona", "piyola, kosa, пиала"),
    ("Idish-tovoq", "Choynak chinni 1L", 35000, 52000, 15, "dona", "choynak, заварочный чайник"),
    ("Idish-tovoq", "Qozon cho'yan 10L", 280000, 360000, 5, "dona", "qozon, kazan, казан"),
    ("Idish-tovoq", "Stakan to'plami (6 ta)", 45000, 65000, 10, "komplekt", "stakan, стаканы"),
    # Oshxona anjomlari
    ("Oshxona anjomlari", "Pichoq oshxona", 25000, 38000, 30, "dona", "pichoq, нож кухонный"),
    ("Oshxona anjomlari", "Kesish taxtasi", 18000, 28000, 20, "dona", "taxta, doska, разделочная доска"),
    ("Oshxona anjomlari", "Skovoroda 26 sm", 95000, 135000, 8, "dona", "skovorodka, tova, сковорода"),
    ("Oshxona anjomlari", "Cho'mich", 12000, 19000, 25, "dona", "cho'mich, kapgir, половник"),
    # Tozalash vositalari
    ("Tozalash vositalari", "Idish yuvish vositasi «Fairy» 500ml", 14000, 19500, 40, "dona",
     "feyri, fairy, idish yuvish, средство для посуды"),
    ("Tozalash vositalari", "Oqartiruvchi «Belizna» 1L", 8000, 12000, 30, "dona",
     "belizna, oqartiruvchi, xlorka, белизна"),
    ("Tozalash vositalari", "Pol yuvish vositasi «Mr.Proper» 1L", 22000, 31000, 20, "dona",
     "mister proper, pol yuvish, мистер пропер"),
    ("Tozalash vositalari", "Gubka (5 ta)", 5000, 8000, 50, "pachka", "gubka, губка для посуды"),
    ("Tozalash vositalari", "Supurgi", 20000, 30000, 15, "dona", "supurgi, venik, веник"),
    ("Tozalash vositalari", "Shvabra", 35000, 50000, 10, "dona", "shvabra, pol artgich, швабра"),
    # Kir yuvish vositalari
    ("Kir yuvish vositalari", "Kir yuvish kukuni «Ariel» 3kg", 55000, 74000, 12, "dona",
     "ariel, kir kukuni, poroshok, стиральный порошок"),
    ("Kir yuvish vositalari", "Kir yuvish kukuni (tortma)", 18000, 25000, 50, "kg",
     "kir kukuni tarozida, развесной порошок"),
    ("Kir yuvish vositalari", "Konditsioner «Lenor» 1L", 28000, 39000, 15, "dona",
     "lenor, konditsioner, ополаскиватель"),
    ("Kir yuvish vositalari", "Kir sovun", 4000, 6500, 80, "dona", "kir sovun, хозяйственное мыло"),
    # Shaxsiy gigiyena
    ("Shaxsiy gigiyena", "Sovun «Safeguard»", 9000, 14000, 40, "dona", "sovun, мыло"),
    ("Shaxsiy gigiyena", "Shampun «Head&Shoulders» 400ml", 45000, 62000, 14, "dona",
     "shampun, шампунь"),
    ("Shaxsiy gigiyena", "Tish pastasi «Colgate»", 15000, 22000, 30, "dona",
     "tish pastasi, колгейт, зубная паста"),
    ("Shaxsiy gigiyena", "Hojatxona qog'ozi (4 rulon)", 12000, 17000, 40, "pachka",
     "tualet qog'ozi, туалетная бумага"),
    # Plastik buyumlar
    ("Plastik buyumlar", "Chelak plastik 10L", 18000, 28000, 20, "dona", "chelak, paqir, ведро"),
    ("Plastik buyumlar", "Tog'ora plastik", 25000, 38000, 12, "dona", "tog'ora, tos, таз"),
    ("Plastik buyumlar", "Axlat chelagi", 30000, 45000, 10, "dona", "axlat chelagi, мусорное ведро"),
    # Elektr mollari
    ("Elektr mollari", "Lampochka LED 10W", 8000, 13000, 100, "dona", "lampochka, chiroq, лампочка"),
    ("Elektr mollari", "Uzaytirgich 5 m (3 rozetka)", 35000, 52000, 15, "dona",
     "udlinitel, uzaytirgich, удлинитель"),
    ("Elektr mollari", "Batareyka AA (4 ta)", 10000, 16000, 30, "pachka", "batareyka, батарейки"),
    ("Elektr mollari", "Elektr sim 2x1.5", 3500, 5500, 300, "metr", "sim, kabel, провод"),
    # Santexnika
    ("Santexnika", "Smesitel oshxona", 120000, 170000, 6, "dona", "kran, smesitel, смеситель"),
    ("Santexnika", "Dush shlangi", 25000, 38000, 10, "dona", "dush shlangi, шланг для душа"),
    ("Santexnika", "FUM lenta", 3000, 5000, 40, "dona", "fum lenta, фум лента"),
    # Asbob-uskunalar
    ("Asbob-uskunalar", "Bolg'a", 30000, 45000, 12, "dona", "bolg'a, molotok, молоток"),
    ("Asbob-uskunalar", "Otvyortka to'plami", 40000, 60000, 8, "komplekt", "otvyortka, отвёртка"),
    ("Asbob-uskunalar", "Mix 100 mm", 18000, 25000, 40, "kg", "mix, gvozd, гвозди"),
    ("Asbob-uskunalar", "Ishchi qo'lqop", 6000, 10000, 60, "juft", "qo'lqop, перчатки рабочие"),
    # Bog' va hovli
    ("Bog' va hovli", "Ketmon", 45000, 65000, 8, "dona", "ketmon, тяпка, мотыга"),
    ("Bog' va hovli", "Suv shlangi", 3000, 5000, 200, "metr", "shlang, поливочный шланг"),
    # Qadoqlash va paketlar
    ("Qadoqlash va paketlar", "Paket (katta)", 500, 1500, 500, "dona", "paket, sumka, пакет"),
    ("Qadoqlash va paketlar", "Axlat paketi 60L (20 ta)", 12000, 18000, 40, "rulon",
     "axlat paketi, мусорные пакеты"),
    ("Qadoqlash va paketlar", "Oziq-ovqat plyonkasi", 15000, 22000, 20, "rulon",
     "plyonka, strech, пищевая плёнка"),
    ("Qadoqlash va paketlar", "Folga", 18000, 26000, 20, "rulon", "folga, фольга"),
    # Uy-ro'zg'or buyumlari
    ("Uy-ro'zg'or buyumlari", "Kiyim ilgich (10 ta)", 15000, 24000, 25, "pachka",
     "veshalka, plechiki, вешалки"),
    ("Uy-ro'zg'or buyumlari", "Dazmol taxtasi", 150000, 210000, 4, "dona",
     "dazmol taxtasi, гладильная доска"),
    ("Uy-ro'zg'or buyumlari", "Sham", 2000, 3500, 100, "dona", "sham, свеча"),
    ("Uy-ro'zg'or buyumlari", "Gugurt (10 ta)", 3000, 5000, 50, "pachka", "gugurt, спички"),

    # --- Qo'shimcha test tovarlari ---
    # Idish-tovoq
    ("Idish-tovoq", "Kosa chinni (lagan)", 9000, 14000, 70, "dona", "kosa, lagan, миска, пиала большая"),
    ("Idish-tovoq", "Lagan katta 35 sm", 40000, 60000, 12, "dona", "lagan, palov lagani, блюдо"),
    ("Idish-tovoq", "Kostryulka 5L (emal)", 85000, 120000, 10, "dona", "kastryul, qozoncha, кастрюля"),
    ("Idish-tovoq", "Termos 1L", 55000, 80000, 14, "dona", "termos, термос"),
    ("Idish-tovoq", "Choy qoshiq (6 ta)", 15000, 24000, 30, "komplekt", "choy qoshiq, чайные ложки"),
    ("Idish-tovoq", "Vilka-qoshiq to'plami (24 ta)", 95000, 140000, 6, "komplekt",
     "vilka, qoshiq, столовые приборы"),
    ("Idish-tovoq", "Shisha banka 1L", 4000, 6500, 100, "dona", "banka, shisha banka, банка стеклянная"),
    # Oshxona anjomlari
    ("Oshxona anjomlari", "Qirg'ich", 15000, 24000, 18, "dona", "qirg'ich, tyorka, тёрка"),
    ("Oshxona anjomlari", "Kafgir", 14000, 22000, 20, "dona", "kafgir, shumovka, шумовка"),
    ("Oshxona anjomlari", "Elak (dumaloq)", 18000, 28000, 12, "dona", "elak, сито"),
    ("Oshxona anjomlari", "Choynak elektr 1.8L", 140000, 195000, 7, "dona",
     "elektr choynak, chaynik, электрочайник"),
    ("Oshxona anjomlari", "Ochqich (konserva)", 8000, 13000, 25, "dona", "ochqich, открывалка"),
    ("Oshxona anjomlari", "Oshxona sochiqi (3 ta)", 25000, 38000, 20, "pachka",
     "oshxona sochiqi, полотенце кухонное"),
    # Tozalash vositalari
    ("Tozalash vositalari", "Oyna tozalagich «Mr.Muscle» 500ml", 18000, 26000, 20, "dona",
     "oyna yuvish, mister muskul, средство для стекол"),
    ("Tozalash vositalari", "Unitaz tozalagich «Domestos» 1L", 24000, 34000, 18, "dona",
     "domestos, unitaz tozalash, доместос"),
    ("Tozalash vositalari", "Chang latta (mikrofibra)", 6000, 10000, 60, "dona",
     "latta, mikrofibra, тряпка, салфетка"),
    ("Tozalash vositalari", "Xokandoz (kalak)", 12000, 18000, 20, "dona", "xokandoz, kalak, совок"),
    ("Tozalash vositalari", "Rezina qo'lqop", 7000, 11000, 50, "juft",
     "rezina qo'lqop, хозяйственные перчатки"),
    ("Tozalash vositalari", "Idish yuvish vositasi (tortma)", 9000, 14000, 40, "litr",
     "idish yuvish quyma, развесное средство для посуды"),
    # Kir yuvish vositalari
    ("Kir yuvish vositalari", "Kir yuvish geli «Persil» 2L", 75000, 99000, 10, "dona",
     "persil, kir yuvish geli, гель для стирки"),
    ("Kir yuvish vositalari", "Dog' ketkazuvchi «Vanish» 450ml", 32000, 45000, 12, "dona",
     "vanish, dog' ketkazuvchi, пятновыводитель"),
    ("Kir yuvish vositalari", "Kir qisqich (20 ta)", 8000, 13000, 30, "pachka",
     "kir qisqich, prishchepka, прищепки"),
    ("Kir yuvish vositalari", "Kir osish arqoni", 1500, 2500, 150, "metr",
     "kir arqoni, bel'yovaya verevka, верёвка бельевая"),
    # Shaxsiy gigiyena
    ("Shaxsiy gigiyena", "Suyuq sovun 500ml", 16000, 23000, 25, "dona", "suyuq sovun, жидкое мыло"),
    ("Shaxsiy gigiyena", "Tish cho'tkasi", 7000, 12000, 50, "dona", "tish cho'tkasi, зубная щётка"),
    ("Shaxsiy gigiyena", "Nam salfetka (100 ta)", 12000, 18000, 35, "pachka",
     "nam salfetka, влажные салфетки"),
    ("Shaxsiy gigiyena", "Qog'oz salfetka (100 ta)", 6000, 9500, 45, "pachka",
     "salfetka, бумажные салфетки"),
    ("Shaxsiy gigiyena", "Soqol olish mashinkasi (5 ta)", 20000, 30000, 20, "pachka",
     "britva, stanok, бритвенный станок"),
    # Plastik buyumlar
    ("Plastik buyumlar", "Konteyner oziq-ovqat (3 ta)", 22000, 33000, 18, "komplekt",
     "konteyner, idishcha, контейнер пищевой"),
    ("Plastik buyumlar", "Savat plastik", 15000, 23000, 20, "dona", "savat, корзина"),
    ("Plastik buyumlar", "Kanistr 20L", 35000, 50000, 8, "dona", "kanistr, suv idishi, канистра"),
    ("Plastik buyumlar", "Plastik stul", 70000, 95000, 10, "dona", "stul, plastik stul, стул пластиковый"),
    ("Plastik buyumlar", "Tuvak (bolalar)", 20000, 30000, 8, "dona", "tuvak, gorshok, горшок детский"),
    # Elektr mollari
    ("Elektr mollari", "Lampochka LED 20W", 14000, 21000, 60, "dona", "lampochka 20, chiroq, лампочка"),
    ("Elektr mollari", "Rozetka (ikki o'rinli)", 15000, 24000, 30, "dona", "rozetka, розетка"),
    ("Elektr mollari", "Vyklyuchatel", 12000, 19000, 30, "dona", "vyklyuchatel, o'chirgich, выключатель"),
    ("Elektr mollari", "Izolenta", 3000, 5000, 80, "dona", "izolenta, изолента"),
    ("Elektr mollari", "Fonar (akkumulyatorli)", 45000, 68000, 10, "dona", "fonar, chiroq, фонарик"),
    ("Elektr mollari", "Batareyka AAA (4 ta)", 10000, 16000, 30, "pachka", "batareyka aaa, мизинчиковые"),
    # Santexnika
    ("Santexnika", "Unitaz bachok armaturasi", 45000, 65000, 8, "komplekt", "bachok armatura, арматура для бачка"),
    ("Santexnika", "Sifon (rakovina)", 25000, 38000, 12, "dona", "sifon, сифон"),
    ("Santexnika", "Kran-buksa", 15000, 23000, 20, "dona", "kran buksa, кран-букса"),
    ("Santexnika", "Shlang (suv ulash) 60 sm", 15000, 22000, 20, "dona", "gibkiy shlang, подводка"),
    ("Santexnika", "Germetik (silikon)", 22000, 32000, 15, "dona", "germetik, silikon, герметик"),
    # Asbob-uskunalar
    ("Asbob-uskunalar", "Ombir (passatij)", 35000, 52000, 10, "dona", "ombir, passatij, плоскогубцы"),
    ("Asbob-uskunalar", "Ruletka 5 m", 20000, 30000, 15, "dona", "ruletka, рулетка"),
    ("Asbob-uskunalar", "Shurup (to'plam)", 15000, 22000, 25, "pachka", "shurup, samorez, саморезы"),
    ("Asbob-uskunalar", "Arra (yog'och uchun)", 40000, 60000, 6, "dona", "arra, ножовка, пила"),
    ("Asbob-uskunalar", "Mo'yqalam (bo'yoq uchun)", 6000, 10000, 40, "dona", "mo'yqalam, kist', кисть"),
    ("Asbob-uskunalar", "Skotch keng", 7000, 11000, 50, "dona", "skotch, лента клейкая"),
    # Bog' va hovli
    ("Bog' va hovli", "Belkurak", 55000, 80000, 6, "dona", "belkurak, lopata, лопата"),
    ("Bog' va hovli", "Tirma (grabli)", 35000, 50000, 6, "dona", "tirma, grabli, грабли"),
    ("Bog' va hovli", "Bog' qaychisi", 40000, 60000, 8, "dona", "bog' qaychi, sekator, секатор"),
    ("Bog' va hovli", "O'g'it (universal)", 12000, 18000, 60, "kg", "o'g'it, udobreniye, удобрение"),
    ("Bog' va hovli", "Urug' (pomidor)", 3000, 5000, 80, "paket", "urug', pomidor urug'i, семена"),
    # Qadoqlash va paketlar
    ("Qadoqlash va paketlar", "Paket (kichik)", 300, 800, 800, "dona", "paket kichik, пакет маленький"),
    ("Qadoqlash va paketlar", "Paket mayka (100 ta)", 15000, 22000, 30, "pachka", "mayka paket, пакеты майка"),
    ("Qadoqlash va paketlar", "Pishirish qog'ozi", 12000, 18000, 20, "rulon", "pergament, пергамент"),
    ("Qadoqlash va paketlar", "Bir martalik stakan (50 ta)", 10000, 15000, 30, "pachka",
     "bir martalik stakan, одноразовые стаканы"),
    ("Qadoqlash va paketlar", "Bir martalik likopcha (50 ta)", 14000, 21000, 25, "pachka",
     "bir martalik tarelka, одноразовые тарелки"),
    # Uy-ro'zg'or buyumlari
    ("Uy-ro'zg'or buyumlari", "Gilam yo'lak", 35000, 50000, 40, "metr", "gilam, yo'lak, дорожка ковровая"),
    ("Uy-ro'zg'or buyumlari", "Dazmol", 160000, 220000, 5, "dona", "dazmol, утюг"),
    ("Uy-ro'zg'or buyumlari", "Oyna (devor, 50x70)", 90000, 130000, 4, "dona", "oyna, ko'zgu, зеркало"),
    ("Uy-ro'zg'or buyumlari", "Qulf (osma)", 25000, 38000, 15, "dona", "qulf, zamok, замок навесной"),
    ("Uy-ro'zg'or buyumlari", "Pashsha lentasi (4 ta)", 4000, 7000, 40, "pachka",
     "pashsha lenta, липкая лента от мух"),
    ("Uy-ro'zg'or buyumlari", "Choyshab to'plami (1.5 kishilik)", 180000, 250000, 6, "komplekt",
     "choyshab, postel, постельное бельё"),
]

FAVORITES = ("Paket (katta)", "Lampochka LED 10W", "Idish yuvish vositasi «Fairy» 500ml")

CUSTOMERS = [
    ("Karim aka", "+998901112233"),
    ("Nodira opa", "+998933334455"),
    ("Sardor", "+998945556677"),
    ("Gulnora", "+998977778899"),
]

SUPPLIERS = [
    ("Xozmak ulgurji baza", "+998712001122"),
    ("Maishiy kimyo distributor", "+998712003344"),
    ("Elektr mollari ombori", "+998712005566"),
]


async def main(reset: bool = False) -> None:
    async with SessionLocal() as db:
        # --- Do'kon va ega ---
        existing = await db.execute(select(User).where(User.email == DEMO_EMAIL))
        owner = existing.scalars().first()

        if owner and reset:
            # Demo do'kon butunlay qayta quriladi. Hamma jadval `store_id`
            # orqali `ON DELETE CASCADE` — bitta DELETE yetarli.
            old_store_id = owner.store_id
            await db.execute(delete(Store).where(Store.id == old_store_id))
            await db.flush()
            db.expunge_all()
            owner = None
            print(f"Eski demo do'kon o'chirildi (id={old_store_id})")

        if owner:
            store = await db.get(Store, owner.store_id)
            print(f"Demo do'kon allaqachon bor: «{store.name}» (id={store.id})")
        else:
            store = Store(
                name="Ombor Xo'jalik",
                store_type=DEMO_STORE_TYPE,
                phone="+998 90 123-45-67",
                address="Toshkent sh., Chilonzor 5-mavze",
                currency="UZS",
                language="uz",
                plan="trial",
                plan_expires_at=date.today() + timedelta(days=settings.TRIAL_DAYS),
                referral_code=generate_referral_code(),
                receipt_footer="Xaridingiz uchun rahmat!",
                low_stock_threshold=Decimal("10"),
            )
            db.add(store)
            await db.flush()

            owner = User(
                store_id=store.id,
                full_name="Ahror Karimov",
                email=DEMO_EMAIL,
                phone="+998901234567",
                hashed_password=get_password_hash(DEMO_PASSWORD),
                is_owner=True,
                # Demo hisob darhol ishlashi kerak — email tasdiqlash
                # bosqichi o'tkazib yuboriladi.
                email_verified=True,
                permissions=default_permissions(),
            )
            db.add(owner)
            await db.flush()
            print(f"Do'kon yaratildi: «{store.name}» · {DEMO_EMAIL} / {DEMO_PASSWORD}")

        # Demo ega — oddiy do'kon egasi. Eski bazada u asosiy admin edi:
        # endi admin alohida hisob (pastda).
        owner.is_superadmin = False
        if store.store_type != DEMO_STORE_TYPE:
            store.store_type = DEMO_STORE_TYPE

        await _seed_admin(db)

        # --- Xodim ---
        worker_result = await db.execute(
            select(User).where(User.store_id == store.id, User.is_owner.is_(False))
        )
        worker = worker_result.scalars().first()
        if not worker:
            perms = default_permissions()
            perms.update({"can_sell": True, "can_sell_debt": True, "can_view_history": True})
            worker = User(
                store_id=store.id,
                full_name="Dilnoza Rahimova",
                role_title="Kassir",
                permissions=perms,
                access_key=generate_access_key(),
                is_owner=False,
            )
            db.add(worker)
            await db.flush()
            print(f"Xodim: {worker.full_name} · kalit {worker.access_key}")

        # --- Kategoriyalar (do'kon turidan) ---
        added = await add_type_categories(db, store.id, DEMO_STORE_TYPE)
        if added:
            print(f"Kategoriyalar qo'shildi: {added} ta")
        cat_result = await db.execute(select(Category).where(Category.store_id == store.id))
        categories = {c.name: c for c in cat_result.scalars().all()}

        # --- Tovarlar ---
        prod_result = await db.execute(select(Product).where(Product.store_id == store.id))
        products = {p.name: p for p in prod_result.scalars().all()}

        created = 0
        for cat_name, name, cost, price, stock, unit, keywords in PRODUCTS:
            if name in products:
                # Avvalroq yaratilgan demo tovarlarga tasnifni to'ldiramiz —
                # qo'lda yozilganini esa ustidan yozmaymiz.
                if not products[name].search_keywords:
                    products[name].search_keywords = keywords
                continue
            product = Product(
                store_id=store.id,
                category_id=categories[cat_name].id,
                name=name,
                # Ichki EAN-13 ko'rinishidagi kod: 20 bilan boshlanadigan
                # diapazon do'kon ichki foydalanishi uchun ajratilgan.
                barcode=f"20{random.randint(10**9, 10**10 - 1)}",
                cost_price=Decimal(str(cost)),
                sale_price=Decimal(str(price)),
                stock=Decimal(str(stock)),
                unit=unit,
                search_keywords=keywords,
                allow_fractional=UNITS[unit].fractional,
                is_favorite=name in FAVORITES,
            )
            db.add(product)
            products[name] = product
            created += 1
        await db.flush()
        if created:
            print(f"Tovarlar qo'shildi: {created} ta")

        # --- Mijozlar va yetkazib beruvchilar ---
        cust_result = await db.execute(select(Customer).where(Customer.store_id == store.id))
        if not cust_result.scalars().first():
            for name, phone in CUSTOMERS:
                db.add(Customer(store_id=store.id, name=name, phone=phone))
            print(f"Mijozlar: {len(CUSTOMERS)} ta")

        sup_result = await db.execute(select(Supplier).where(Supplier.store_id == store.id))
        if not sup_result.scalars().first():
            for name, phone in SUPPLIERS:
                db.add(Supplier(store_id=store.id, name=name, phone=phone))
            print(f"Yetkazib beruvchilar: {len(SUPPLIERS)} ta")

        # --- Xarajat turkumlari ---
        exp_result = await db.execute(
            select(ExpenseCategory).where(ExpenseCategory.store_id == store.id)
        )
        if not exp_result.scalars().first():
            for name in ("Ijara", "Ish haqi", "Kommunal", "Transport"):
                db.add(ExpenseCategory(store_id=store.id, name=name))
            db.add(
                Expense(
                    store_id=store.id,
                    created_by_id=owner.id,
                    title="Do'kon ijarasi",
                    amount=Decimal("3500000"),
                    spent_on=date.today().replace(day=1),
                )
            )

        await db.flush()

        # --- Savdo tarixi ---
        sale_result = await db.execute(select(Sale).where(Sale.store_id == store.id).limit(1))
        if sale_result.scalars().first():
            print("Savdo tarixi allaqachon bor — o'tkazib yuborildi")
        else:
            await _seed_sales(db, store, owner, worker, list(products.values()))

        await db.commit()

    print("\nTayyor. Kirish:")
    print(f"  Do'kon egasi : {DEMO_EMAIL} / {DEMO_PASSWORD}")
    print(f"  Asosiy admin : {ADMIN_EMAIL} / {ADMIN_PASSWORD}")


async def _seed_admin(db) -> None:
    """
    Asosiy admin va uning xizmat do'koni.

    Admin kassada ishlamaydi, lekin `User.store_id` majburiy — shuning
    uchun unga bo'sh xizmat do'koni beriladi. U admin ro'yxatlarida
    ko'rinmaydi. Parol faqat YANGI hisobda o'rnatiladi: qayta ishga
    tushirish admin o'zgartirgan parolni qaytarib yubormasligi kerak.
    """
    admin = (
        await db.execute(select(User).where(User.email == ADMIN_EMAIL))
    ).scalars().first()
    if admin:
        admin.is_superadmin = True
        return

    store = Store(
        name="Ombor — boshqaruv",
        store_type="general",
        plan="premium",
        referral_code=generate_referral_code(),
    )
    db.add(store)
    await db.flush()
    db.add(
        User(
            store_id=store.id,
            full_name="Asosiy admin",
            email=ADMIN_EMAIL,
            hashed_password=get_password_hash(ADMIN_PASSWORD),
            is_owner=True,
            is_superadmin=True,
            email_verified=True,
            permissions=default_permissions(),
        )
    )
    await db.flush()
    print(f"Asosiy admin yaratildi: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")


async def _seed_sales(db, store, owner, worker, products) -> None:
    """
    Oxirgi 14 kunlik savdo.

    Kunlar bo'yicha tasodifiy, lekin ishonchli taqsimot: hafta oxiri
    kunduzgidan ko'proq. Statistika ekrani bo'sh grafik bilan emas,
    real ko'rinishda ochilishi uchun.
    """
    sellers = [owner, worker]
    receipt_no = store.receipt_counter
    now = datetime.now(timezone.utc)
    total_sales = 0

    for days_ago in range(13, -1, -1):
        day = now - timedelta(days=days_ago)
        # Dam olish kunida savdo jonliroq.
        count = random.randint(12, 26) if day.weekday() >= 5 else random.randint(6, 16)

        for _ in range(count):
            picked = random.sample(products, random.randint(1, 5))
            items = []
            subtotal = Decimal("0")
            cost_total = Decimal("0")

            for product in picked:
                qty = Decimal(str(random.randint(1, 4)))
                line_total = (product.sale_price * qty).quantize(Decimal("0.01"))
                line_cost = (product.cost_price * qty).quantize(Decimal("0.01"))

                items.append(
                    SaleItem(
                        product_id=product.id,
                        product_name=product.name,
                        barcode=product.barcode,
                        unit=product.unit,
                        qty=qty,
                        catalog_price=product.sale_price,
                        price=product.sale_price,
                        discount=Decimal("0"),
                        total=line_total,
                        cost_price=product.cost_price,
                    )
                )
                subtotal += line_total
                cost_total += line_cost

            receipt_no += 1
            payment = random.choices(["cash", "card", "transfer"], weights=[62, 33, 5])[0]

            sale = Sale(
                store_id=store.id,
                receipt_no=receipt_no,
                seller_id=random.choice(sellers).id,
                subtotal=subtotal,
                discount_total=Decimal("0"),
                total=subtotal,
                payment_type=payment,
                paid_cash=subtotal if payment == "cash" else Decimal("0"),
                paid_card=subtotal if payment == "card" else Decimal("0"),
                paid_transfer=subtotal if payment == "transfer" else Decimal("0"),
                cost_total=cost_total,
                profit_total=subtotal - cost_total,
                items=items,
                # Vaqt ish kuni ichida: ertalab 8 dan kechqurun 21 gacha.
                created_at=day.replace(
                    hour=random.randint(8, 21), minute=random.randint(0, 59)
                ),
            )
            db.add(sale)
            total_sales += 1

    store.receipt_counter = receipt_no
    await db.flush()
    print(f"Savdo tarixi: {total_sales} ta chek (14 kun)")


if __name__ == "__main__":
    # `--reset`: demo do'konni (tovar, savdo, xodim — hammasi) o'chirib,
    # noldan quradi. Usiz skript faqat yetishmaganini qo'shadi.
    asyncio.run(main(reset="--reset" in sys.argv))
