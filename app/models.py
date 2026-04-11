import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, Enum, ForeignKey, Integer,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    admin = "admin"
    warehouse_manager = "warehouse_manager"
    staff = "staff"
    partner = "partner"


class WarehouseType(str, enum.Enum):
    physical = "physical"
    virtual_node = "virtual_node"


class MovementType(str, enum.Enum):
    in_ = "in"
    out = "out"
    adjust_add = "adjust_add"
    adjust_sub = "adjust_sub"
    transfer_in = "transfer_in"
    transfer_out = "transfer_out"
    loan_out = "loan_out"
    loan_return = "loan_return"
    consign_in = "consign_in"
    consign_out = "consign_out"


MOVEMENT_LABELS = {
    MovementType.in_: "入庫 / In",
    MovementType.out: "出庫 / Out",
    MovementType.adjust_add: "盤點調增 / Adj+",
    MovementType.adjust_sub: "盤點調減 / Adj-",
    MovementType.transfer_in: "轉入 / Transfer In",
    MovementType.transfer_out: "轉出 / Transfer Out",
    MovementType.loan_out: "借出 / Loan Out",
    MovementType.loan_return: "歸還 / Loan Return",
    MovementType.consign_in: "代管入 / Consign In",
    MovementType.consign_out: "代管出 / Consign Out",
}

OUTBOUND_TYPES = {
    MovementType.out,
    MovementType.adjust_sub,
    MovementType.transfer_out,
    MovementType.loan_out,
    MovementType.consign_out,
}


class LoanStatus(str, enum.Enum):
    active = "active"
    partial_returned = "partial_returned"
    fully_returned = "fully_returned"
    cancelled = "cancelled"


LOAN_STATUS_BADGE = {
    LoanStatus.active: "primary",
    LoanStatus.partial_returned: "warning",
    LoanStatus.fully_returned: "success",
    LoanStatus.cancelled: "secondary",
}


class PartnerType(str, enum.Enum):
    logistics_3pl = "3pl"
    supplier = "supplier"
    both = "both"


class ConsignmentStatus(str, enum.Enum):
    active = "active"
    settled = "settled"
    cancelled = "cancelled"


CONSIGNMENT_STATUS_BADGE = {
    ConsignmentStatus.active: "primary",
    ConsignmentStatus.settled: "success",
    ConsignmentStatus.cancelled: "secondary",
}


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.staff, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # warehouse_manager: which warehouse this user manages (optional)
    assigned_warehouse_id: Mapped[int | None] = mapped_column(
        ForeignKey("warehouses.id", use_alter=True, name="fk_user_warehouse"),
        nullable=True,
    )
    # partner: which 3PL partner this user belongs to (optional)
    partner_id: Mapped[int | None] = mapped_column(
        ForeignKey("partners.id", use_alter=True, name="fk_user_partner"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    assigned_warehouse: Mapped["Warehouse | None"] = relationship(
        "Warehouse", foreign_keys=[assigned_warehouse_id], back_populates="assigned_users"
    )
    partner: Mapped["Partner | None"] = relationship(
        "Partner", foreign_keys=[partner_id], back_populates="users"
    )
    movements: Mapped[list["InventoryMovement"]] = relationship(back_populates="user")
    loans_created: Mapped[list["StockLoan"]] = relationship(back_populates="created_by_user")
    consignments_created: Mapped[list["Consignment"]] = relationship(back_populates="created_by_user")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    warehouse_type: Mapped[WarehouseType] = mapped_column(
        Enum(WarehouseType), default=WarehouseType.physical, nullable=False
    )
    # Multi-tier: parent_id = None means top-level (regional); set to parent for micro-warehouses
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("warehouses.id"), nullable=True
    )
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    parent: Mapped["Warehouse | None"] = relationship(
        "Warehouse", remote_side="Warehouse.id", back_populates="children"
    )
    children: Mapped[list["Warehouse"]] = relationship("Warehouse", back_populates="parent")
    assigned_users: Mapped[list["User"]] = relationship(
        "User", foreign_keys="User.assigned_warehouse_id", back_populates="assigned_warehouse"
    )
    stock_levels: Mapped[list["StockLevel"]] = relationship(back_populates="warehouse")
    movements: Mapped[list["InventoryMovement"]] = relationship(back_populates="warehouse")
    loans_from: Mapped[list["StockLoan"]] = relationship(
        "StockLoan", foreign_keys="StockLoan.from_warehouse_id", back_populates="from_warehouse"
    )
    loans_to: Mapped[list["StockLoan"]] = relationship(
        "StockLoan", foreign_keys="StockLoan.to_warehouse_id", back_populates="to_warehouse"
    )
    consignments: Mapped[list["Consignment"]] = relationship(back_populates="warehouse")
    virtual_memberships: Mapped[list["VirtualWarehouseMember"]] = relationship(
        back_populates="warehouse"
    )


class VirtualWarehouse(Base):
    """A named virtual stock pool that aggregates stock from multiple physical warehouses."""

    __tablename__ = "virtual_warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)

    members: Mapped[list["VirtualWarehouseMember"]] = relationship(
        back_populates="virtual_warehouse", cascade="all, delete-orphan"
    )


class VirtualWarehouseMember(Base):
    """Maps a physical warehouse into a virtual warehouse pool."""

    __tablename__ = "virtual_warehouse_members"
    __table_args__ = (UniqueConstraint("virtual_warehouse_id", "warehouse_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    virtual_warehouse_id: Mapped[int] = mapped_column(
        ForeignKey("virtual_warehouses.id"), nullable=False
    )
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)

    virtual_warehouse: Mapped["VirtualWarehouse"] = relationship(back_populates="members")
    warehouse: Mapped["Warehouse"] = relationship(back_populates="virtual_memberships")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
    unit: Mapped[str] = mapped_column(String(16), default="pcs", nullable=False)
    cost_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    reorder_point: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expiry_warning_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expiration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    storage_method: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)

    category: Mapped["Category | None"] = relationship(back_populates="products")
    stock_levels: Mapped[list["StockLevel"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    movements: Mapped[list["InventoryMovement"]] = relationship(back_populates="product")
    loan_lines: Mapped[list["StockLoan"]] = relationship(back_populates="product")
    consignment_lines: Mapped[list["ConsignmentLine"]] = relationship(back_populates="product")

    @property
    def days_until_expiry(self) -> int | None:
        if not self.expiration_date:
            return None
        return (self.expiration_date - date.today()).days

    @property
    def expiry_status(self) -> str:
        days = self.days_until_expiry
        if days is None:
            return "none"
        if days < 0:
            return "expired"
        if self.expiry_warning_days and days <= self.expiry_warning_days:
            return "expiring_soon"
        return "normal"


class StockLevel(Base):
    __tablename__ = "stock_levels"
    __table_args__ = (UniqueConstraint("product_id", "warehouse_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    product: Mapped["Product"] = relationship(back_populates="stock_levels")
    warehouse: Mapped["Warehouse"] = relationship(back_populates="stock_levels")


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    movement_type: Mapped[MovementType] = mapped_column(Enum(MovementType), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)

    product: Mapped["Product"] = relationship(back_populates="movements")
    warehouse: Mapped["Warehouse"] = relationship(back_populates="movements")
    user: Mapped["User"] = relationship(back_populates="movements")


class StockLoan(Base):
    """Tracks inter-warehouse borrowing (借調系統)."""

    __tablename__ = "stock_loans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    from_warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    to_warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity_borrowed: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_returned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[LoanStatus] = mapped_column(
        Enum(LoanStatus), default=LoanStatus.active, nullable=False
    )
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_return_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_return_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    from_warehouse: Mapped["Warehouse"] = relationship(
        "Warehouse", foreign_keys=[from_warehouse_id], back_populates="loans_from"
    )
    to_warehouse: Mapped["Warehouse"] = relationship(
        "Warehouse", foreign_keys=[to_warehouse_id], back_populates="loans_to"
    )
    product: Mapped["Product"] = relationship(back_populates="loan_lines")
    created_by_user: Mapped["User"] = relationship(back_populates="loans_created")


class Partner(Base):
    """3PL / logistics partners."""

    __tablename__ = "partners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    partner_type: Mapped[PartnerType] = mapped_column(
        Enum(PartnerType), default=PartnerType.logistics_3pl, nullable=False
    )
    contact_person: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)

    users: Mapped[list["User"]] = relationship(
        "User", foreign_keys="User.partner_id", back_populates="partner"
    )
    consignments: Mapped[list["Consignment"]] = relationship(back_populates="partner")


class Consignment(Base):
    """3PL consignment (代管寄存) header."""

    __tablename__ = "consignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    consignment_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False)
    status: Mapped[ConsignmentStatus] = mapped_column(
        Enum(ConsignmentStatus), default=ConsignmentStatus.active, nullable=False
    )
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    partner: Mapped["Partner"] = relationship(back_populates="consignments")
    warehouse: Mapped["Warehouse"] = relationship(back_populates="consignments")
    created_by_user: Mapped["User"] = relationship(back_populates="consignments_created")
    lines: Mapped[list["ConsignmentLine"]] = relationship(
        back_populates="consignment", cascade="all, delete-orphan"
    )


class ConsignmentLine(Base):
    """Individual product line in a 3PL consignment."""

    __tablename__ = "consignment_lines"
    __table_args__ = (UniqueConstraint("consignment_id", "product_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    consignment_id: Mapped[int] = mapped_column(ForeignKey("consignments.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity_consigned: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    consignment: Mapped["Consignment"] = relationship(back_populates="lines")
    product: Mapped["Product"] = relationship(back_populates="consignment_lines")
