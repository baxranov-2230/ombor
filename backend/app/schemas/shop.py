"""Onlayn do'kon sxemalari: buyurtmalar, bannerlar, bildirishnomalar."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class OrderItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    qty: Decimal
    price: Decimal
    total: Decimal

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    order_no: int
    created_at: datetime

    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    delivery_address: Optional[str] = None
    delivery_lat: Optional[Decimal] = None
    delivery_lon: Optional[Decimal] = None
    comment: Optional[str] = None

    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal

    status: str
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    canceled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    sale_id: Optional[int] = None

    items: list[OrderItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class OrderStatusUpdate(BaseModel):
    status: str = Field(pattern="^(new|accepted|ready|delivered|canceled)$")
    cancel_reason: Optional[str] = Field(default=None, max_length=300)


class OrderPublicItemIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)


class OrderPublicCreate(BaseModel):
    """Xaridor onlayn do'kondan yuboradigan buyurtma (autentifikatsiyasiz)."""

    customer_name: str = Field(min_length=2, max_length=200)
    customer_phone: str = Field(min_length=5, max_length=32)
    delivery_address: Optional[str] = Field(default=None, max_length=400)
    delivery_lat: Optional[Decimal] = Field(default=None, ge=-90, le=90)
    delivery_lon: Optional[Decimal] = Field(default=None, ge=-180, le=180)
    comment: Optional[str] = None
    items: list[OrderPublicItemIn] = Field(min_length=1)


class BannerCreate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    image_path: str = Field(min_length=1, max_length=300)
    link_url: Optional[str] = Field(default=None, max_length=500)
    product_id: Optional[int] = None
    sort_order: int = 0
    is_active: bool = True


class BannerUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    image_path: Optional[str] = Field(default=None, max_length=300)
    link_url: Optional[str] = Field(default=None, max_length=500)
    product_id: Optional[int] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class BannerOut(BannerCreate):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    body: Optional[str] = None
    link: Optional[str] = None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}
