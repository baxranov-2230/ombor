"""
Namoyish uchun ma'lumot: do'kon, xodim, kategoriyalar, tovarlar va savdo.

Ishga tushirish:
    docker exec ombor_backend python scripts/seed.py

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

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.permissions import default_permissions  # noqa: E402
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

DEMO_EMAIL = "demo@ombor.uz"
DEMO_PASSWORD = "demo1234"

# (kategoriya, nom, tannarx, sotuv narxi, qoldiq, birlik)
PRODUCTS = [
    ("Ichimliklar", "Coca-Cola 1L", 8000, 12000, 48, "dona"),
    ("Ichimliklar", "Fanta 1L", 7500, 11000, 36, "dona"),
    ("Ichimliklar", "Suv «Hydrolife» 1L", 2500, 4000, 120, "dona"),
    ("Ichimliklar", "Choy «Lipton» 250g", 18000, 26000, 24, "dona"),
    ("Ichimliklar", "Kofe «Nescafe» 100g", 42000, 58000, 15, "dona"),
    ("Non va shirinlik", "Non (oddiy)", 2500, 4000, 60, "dona"),
    ("Non va shirinlik", "Bulochka", 2000, 3500, 40, "dona"),
    ("Non va shirinlik", "Tort «Praga» 1kg", 65000, 95000, 6, "dona"),
    ("Non va shirinlik", "Pechenye «Yubileynoye»", 8000, 12500, 30, "dona"),
    ("Sut mahsulotlari", "Sut 1L", 9000, 13000, 25, "dona"),
    ("Sut mahsulotlari", "Qatiq 500g", 7000, 10000, 18, "dona"),
    ("Sut mahsulotlari", "Tvorog 250g", 12000, 17000, 12, "dona"),
    ("Sut mahsulotlari", "Sariyog' 200g", 24000, 33000, 20, "dona"),
    ("Bakaleya", "Guruch (Lazer)", 14000, 19000, 85, "kg"),
    ("Bakaleya", "Shakar", 11000, 15000, 120, "kg"),
    ("Bakaleya", "Un (oliy nav)", 6500, 9000, 200, "kg"),
    ("Bakaleya", "Yog' «Oleyna» 1L", 26000, 35000, 32, "dona"),
    ("Bakaleya", "Makaron 400g", 6000, 9500, 45, "dona"),
    ("Maishiy", "Sovun «Safeguard»", 9000, 14000, 40, "dona"),
    ("Maishiy", "Shampun «Head&Shoulders»", 45000, 62000, 14, "dona"),
    ("Maishiy", "Kir yuvish kukuni 3kg", 55000, 74000, 10, "dona"),
    ("Maishiy", "Paket (katta)", 500, 1500, 500, "dona"),
    # Ovozli qidiruvni sinash uchun: ikkita qizil ruchka — «qizil
    # chiqilloq ruchka» deyilsa tanlash oynasi chiqadi, «Pilot ruchka»
    # yoki «ko'k ruchka» deyilsa savatga darhol tushadi.
    ("Kanselyariya", "Ruchka «Pilot» qizil", 3000, 5000, 50, "dona"),
    ("Kanselyariya", "Ruchka «Erich Krause» qizil", 2500, 4000, 60, "dona"),
    ("Kanselyariya", "Ruchka «Erich Krause» ko'k", 2500, 4000, 80, "dona"),
    # Ro'yxatni aytish uchun: «ikkita qizil chiqilloq ruchka, uchta katak
    # daftar va bitta oq o'chirg'ich».
    ("Kanselyariya", "Daftar 48 varaq (katak)", 3000, 5000, 100, "dona"),
    ("Kanselyariya", "Daftar 48 varaq (chiziqli)", 3000, 5000, 70, "dona"),
    ("Kanselyariya", "O'chirg'ich (oq)", 1000, 2000, 90, "dona"),
]

# Tovar tasnifi: xalqona nomlar va ruscha variantlar — kassadagi
# (ovozli) qidiruv shular bo'yicha ham topadi.
SEARCH_KEYWORDS = {
    "Coca-Cola 1L": "kola, koka-kola, кока-кола, gazli suv",
    "Fanta 1L": "fanta, фанта, apelsinli gazli suv",
    "Suv «Hydrolife» 1L": "suv, mineral suv, gazsiz suv, вода, минералка",
    "Choy «Lipton» 250g": "choy, qora choy, чай, липтон",
    "Kofe «Nescafe» 100g": "kofe, qahva, кофе, нескафе",
    "Non (oddiy)": "non, хлеб, лепёшка",
    "Sut 1L": "sut, молоко",
    "Qatiq 500g": "qatiq, катык, кефир",
    "Tvorog 250g": "tvorog, suzma, творог",
    "Sariyog' 200g": "sariyog', сливочное масло",
    "Guruch (Lazer)": "guruch, рис, лазер",
    "Shakar": "shakar, qand, сахар",
    "Un (oliy nav)": "un, мука",
    "Yog' «Oleyna» 1L": "o'simlik yog'i, kungaboqar yog'i, масло подсолнечное, олейна",
    "Makaron 400g": "makaron, макароны, спагетти",
    "Sovun «Safeguard»": "sovun, мыло",
    "Shampun «Head&Shoulders»": "shampun, шампунь, хэд энд шолдерс",
    "Kir yuvish kukuni 3kg": "kir kukuni, poroshok, стиральный порошок",
    "Paket (katta)": "paket, sumka, пакет, кулёк",
    "Ruchka «Pilot» qizil": "qizil chiqilloq ruchka, avtomat ruchka, гелевая ручка, красная ручка",
    "Ruchka «Erich Krause» qizil": "qizil chiqilloq ruchka, avtomat ruchka, красная ручка",
    "Ruchka «Erich Krause» ko'k": "ko'k ruchka, sharikli ruchka, синяя ручка",
    "Daftar 48 varaq (katak)": "katak daftar, kletkali daftar, тетрадь в клетку",
    "Daftar 48 varaq (chiziqli)": "chiziqli daftar, тетрадь в линейку",
    "O'chirg'ich (oq)": "oq o'chirg'ich, rezinka, ластик, стёрка",
}

CATEGORY_COLORS = {
    "Ichimliklar": "#22D3EE",
    "Non va shirinlik": "#F59E0B",
    "Sut mahsulotlari": "#818CF8",
    "Bakaleya": "#4ADE80",
    "Maishiy": "#A78BFA",
    "Kanselyariya": "#F472B6",
}

CUSTOMERS = [
    ("Karim aka", "+998901112233"),
    ("Nodira opa", "+998933334455"),
    ("Sardor", "+998945556677"),
    ("Gulnora", "+998977778899"),
]

SUPPLIERS = [
    ("Coca-Cola distributor", "+998712001122"),
    ("Non zavodi «Nasiba»", "+998712003344"),
    ("Bakaleya baza", "+998712005566"),
]


async def main() -> None:
    async with SessionLocal() as db:
        # --- Do'kon va ega ---
        existing = await db.execute(select(User).where(User.email == DEMO_EMAIL))
        owner = existing.scalars().first()

        if owner:
            store = await db.get(Store, owner.store_id)
            print(f"Demo do'kon allaqachon bor: «{store.name}» (id={store.id})")
        else:
            store = Store(
                name="Ombor Demo",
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

        # --- Kategoriyalar ---
        cat_result = await db.execute(select(Category).where(Category.store_id == store.id))
        categories = {c.name: c for c in cat_result.scalars().all()}

        for index, name in enumerate(CATEGORY_COLORS):
            if name not in categories:
                category = Category(
                    store_id=store.id,
                    name=name,
                    color=CATEGORY_COLORS[name],
                    sort_order=index,
                )
                db.add(category)
                categories[name] = category
        await db.flush()

        # --- Tovarlar ---
        prod_result = await db.execute(select(Product).where(Product.store_id == store.id))
        products = {p.name: p for p in prod_result.scalars().all()}

        created = 0
        for cat_name, name, cost, price, stock, unit in PRODUCTS:
            if name in products:
                # Avvalroq yaratilgan demo tovarlarga tasnifni to'ldiramiz —
                # qo'lda yozilganini esa ustidan yozmaymiz.
                if not products[name].search_keywords:
                    products[name].search_keywords = SEARCH_KEYWORDS.get(name)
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
                search_keywords=SEARCH_KEYWORDS.get(name),
                allow_fractional=(unit == "kg"),
                is_favorite=name in ("Non (oddiy)", "Paket (katta)", "Suv «Hydrolife» 1L"),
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
    print(f"  Email : {DEMO_EMAIL}")
    print(f"  Parol : {DEMO_PASSWORD}")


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
    asyncio.run(main())
