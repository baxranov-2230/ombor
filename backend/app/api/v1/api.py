from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    categories,
    customers,
    debts,
    docs,
    expenses,
    imports,
    labels,
    orders,
    products,
    returns,
    sales,
    settings_api,
    stats,
    stockin,
    suppliers,
    team,
)

api_router = APIRouter()

# --- Kirish ---
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])

# --- Katalog ---
api_router.include_router(products.router, prefix="/products", tags=["products"])
api_router.include_router(categories.router, prefix="/categories", tags=["categories"])

# --- Savdo ---
api_router.include_router(sales.router, prefix="/sales", tags=["sales"])
api_router.include_router(debts.router, prefix="/debts", tags=["debts"])
api_router.include_router(returns.router, prefix="/returns", tags=["returns"])

# --- Ombor ---
api_router.include_router(stockin.router, prefix="/stock-ins", tags=["stock"])
api_router.include_router(docs.router, prefix="/stock", tags=["stock"])
api_router.include_router(labels.router, prefix="/labels", tags=["labels"])

# --- Kontragentlar ---
api_router.include_router(customers.router, prefix="/customers", tags=["customers"])
api_router.include_router(suppliers.router, prefix="/suppliers", tags=["suppliers"])

# --- Moliya va hisobot ---
api_router.include_router(expenses.router, prefix="/expenses", tags=["expenses"])
api_router.include_router(stats.router, prefix="/stats", tags=["stats"])

# --- Onlayn do'kon ---
api_router.include_router(orders.router, prefix="/orders", tags=["orders"])
# Ochiq API: xaridor uchun, token talab qilinmaydi.
api_router.include_router(orders.public_router, prefix="/shop", tags=["shop-public"])

# --- Tizim ---
api_router.include_router(team.router, prefix="/team", tags=["team"])
api_router.include_router(settings_api.router, prefix="/settings", tags=["settings"])
api_router.include_router(imports.router, prefix="/import", tags=["import"])

# --- Asosiy admin: quyi do'konlar ---
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
