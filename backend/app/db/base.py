"""
Barcha modellarni ro'yxatdan o'tkazish.

Alembic sxemani `Base.metadata` dan o'qiydi, u esa faqat IMPORT qilingan
modellarni biladi. Shu fayl import qilinmasa, migratsiya "jadval yo'q"
deb hisoblab, uni o'chirishga urinadi — shuning uchun `main.py` va
`alembic/env.py` aynan shuni chaqiradi.
"""

from app.db.base_class import Base  # noqa: F401
from app.models.store import Store, Subscription  # noqa: F401
from app.models.user import Device, OtpCode, RefreshToken, User  # noqa: F401
from app.models.catalog import Category, Product  # noqa: F401
from app.models.partner import Customer, Supplier  # noqa: F401
from app.models.sale import (  # noqa: F401
    DebtPayment,
    HeldCart,
    Sale,
    SaleItem,
)
from app.models.stock import (  # noqa: F401
    Audit,
    AuditItem,
    StockIn,
    StockInItem,
    WriteOff,
    WriteOffItem,
)
from app.models.returns import (  # noqa: F401
    SaleReturn,
    SaleReturnItem,
    SupplierPayment,
    SupplierReturn,
    SupplierReturnItem,
)
from app.models.finance import Expense, ExpenseCategory  # noqa: F401
from app.models.shop import (  # noqa: F401
    Banner,
    Notification,
    Order,
    OrderItem,
)
