import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.db import Base


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(120), nullable=False, default="Foodie")
    city = Column(String(80), nullable=False, default="Bengaluru")
    address_line = Column(String(255), nullable=False, default="MG Road, Bengaluru")
    lat = Column(Float, nullable=False, default=12.9716)
    lng = Column(Float, nullable=False, default=77.5946)
    diet = Column(String(20), nullable=False, default="veg")  # veg, nonveg, jain
    allergens = Column(JSON, nullable=False, default=list)
    default_budget = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(16), primary_key=True)  # R001..R120
    name = Column(String(200), nullable=False)
    city = Column(String(80), index=True, nullable=False)
    cuisine = Column(String(80), index=True, nullable=False)
    description = Column(Text, nullable=False, default="")
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    rating = Column(Float, nullable=False)
    open_hours = Column(String(32), nullable=False)
    is_open = Column(Boolean, nullable=False, default=True)
    price_band = Column(Integer, nullable=False, default=2)

    dishes = relationship("Dish", back_populates="restaurant")


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(16), primary_key=True)  # D0001..D3000
    restaurant_id = Column(String(16), ForeignKey("restaurants.id"), index=True, nullable=False)
    name = Column(String(200), index=True, nullable=False)
    veg_type = Column(String(20), nullable=False)  # veg, egg, nonveg
    jain_friendly = Column(Boolean, nullable=False, default=False)
    spice_level = Column(Integer, nullable=False, default=1)  # 0..5
    allergens = Column(JSON, nullable=False, default=list)
    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer, nullable=False)
    rating = Column(Float, nullable=False)

    restaurant = relationship("Restaurant", back_populates="dishes")


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    dish_id = Column(String(16), ForeignKey("dishes.id"), nullable=False)
    restaurant_id = Column(String(16), ForeignKey("restaurants.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    dish = relationship("Dish")
    restaurant = relationship("Restaurant")


class OrderPreview(Base):
    __tablename__ = "order_previews"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    cart_snapshot = Column(JSON, nullable=False)
    cart_hash = Column(String(64), nullable=False)
    total = Column(Integer, nullable=False)
    address_snapshot = Column(JSON, nullable=False)
    requires_high_value_confirm = Column(Boolean, nullable=False, default=False)
    high_value_confirmed = Column(Boolean, nullable=False, default=False)
    used = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    restaurant_id = Column(String(16), ForeignKey("restaurants.id"), nullable=False)
    items = Column(JSON, nullable=False)
    total = Column(Integer, nullable=False)
    address_snapshot = Column(JSON, nullable=False)
    status = Column(String(32), nullable=False, default="PLACED")
    eta_minutes = Column(Integer, nullable=False, default=30)
    preview_id = Column(String(36), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    restaurant = relationship("Restaurant")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    messages = Column(JSON, nullable=False, default=list)
    pending_preview_id = Column(String(36), nullable=True)
    user_confirmed_after_preview = Column(Boolean, nullable=False, default=False)
    high_value_confirmed_after_preview = Column(Boolean, nullable=False, default=False)
    chat_allergens = Column(JSON, nullable=False, default=list)
    chat_budget = Column(Integer, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class GroupOrder(Base):
    __tablename__ = "group_orders"

    id = Column(String(36), primary_key=True, default=new_uuid)
    share_code = Column(String(16), unique=True, index=True, nullable=False)
    host_user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    restaurant_id = Column(String(16), ForeignKey("restaurants.id"), nullable=True)
    city = Column(String(80), nullable=False, default="Bengaluru")
    status = Column(String(20), nullable=False, default="OPEN")  # OPEN, ORDERED
    order_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class GroupOrderItem(Base):
    __tablename__ = "group_order_items"

    id = Column(String(36), primary_key=True, default=new_uuid)
    group_id = Column(String(36), ForeignKey("group_orders.id"), index=True, nullable=False)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    member_name = Column(String(120), nullable=False)
    dish_id = Column(String(16), ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    dish = relationship("Dish")
