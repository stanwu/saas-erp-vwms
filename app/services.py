"""Service layer for VWMS business operations."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Consignment, ConsignmentLine, ConsignmentStatus,
    InventoryMovement, LoanStatus, MovementType, OUTBOUND_TYPES,
    Product, StockLevel, StockLoan, User, VirtualWarehouseMember,
)
from app.security import verify_password


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def authenticate_user(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if not user or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


# ---------------------------------------------------------------------------
# Number generators
# ---------------------------------------------------------------------------

def generate_loan_number(db: Session) -> str:
    year = datetime.now().year
    prefix = f"LN-{year}-"
    count = db.scalar(
        select(func.count()).select_from(StockLoan).where(StockLoan.loan_number.like(f"{prefix}%"))
    ) or 0
    return f"{prefix}{count + 1:05d}"


def generate_consignment_number(db: Session) -> str:
    year = datetime.now().year
    prefix = f"CS-{year}-"
    count = db.scalar(
        select(func.count())
        .select_from(Consignment)
        .where(Consignment.consignment_number.like(f"{prefix}%"))
    ) or 0
    return f"{prefix}{count + 1:05d}"


# ---------------------------------------------------------------------------
# Inventory movement
# ---------------------------------------------------------------------------

def record_movement(
    db: Session,
    product_id: int,
    warehouse_id: int,
    movement_type: MovementType,
    quantity: int,
    user_id: int,
    reference_type: str | None = None,
    reference_id: int | None = None,
    note: str = "",
) -> InventoryMovement:
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    stock_level = db.scalar(
        select(StockLevel).where(
            StockLevel.product_id == product_id,
            StockLevel.warehouse_id == warehouse_id,
        )
    )
    if stock_level is None:
        stock_level = StockLevel(product_id=product_id, warehouse_id=warehouse_id, quantity=0)
        db.add(stock_level)
        db.flush()

    delta = -quantity if movement_type in OUTBOUND_TYPES else quantity
    new_quantity = stock_level.quantity + delta
    if new_quantity < 0:
        raise ValueError("Insufficient stock")

    stock_level.quantity = new_quantity
    movement = InventoryMovement(
        product_id=product_id,
        warehouse_id=warehouse_id,
        movement_type=movement_type,
        quantity=quantity,
        user_id=user_id,
        reference_type=reference_type,
        reference_id=reference_id,
        note=note,
    )
    db.add(movement)
    db.flush()
    return movement


# ---------------------------------------------------------------------------
# Virtual Warehouse
# ---------------------------------------------------------------------------

def calc_virtual_stock(db: Session, virtual_warehouse_id: int) -> list[dict]:
    """
    Return aggregated stock per product across all member warehouses.
    Result: [{"product": Product, "total_qty": int}, ...]
    """
    rows = db.execute(
        select(Product, func.coalesce(func.sum(StockLevel.quantity), 0).label("total_qty"))
        .join(StockLevel, StockLevel.product_id == Product.id)
        .join(VirtualWarehouseMember, VirtualWarehouseMember.warehouse_id == StockLevel.warehouse_id)
        .where(VirtualWarehouseMember.virtual_warehouse_id == virtual_warehouse_id)
        .group_by(Product.id)
        .order_by(Product.sku)
    ).all()
    return [{"product": product, "total_qty": int(total_qty or 0)} for product, total_qty in rows]


# ---------------------------------------------------------------------------
# Stock Loans (借調系統)
# ---------------------------------------------------------------------------

def create_loan(
    db: Session,
    from_warehouse_id: int,
    to_warehouse_id: int,
    product_id: int,
    quantity: int,
    user_id: int,
    expected_return_at: datetime | None = None,
    note: str = "",
) -> StockLoan:
    if from_warehouse_id == to_warehouse_id:
        raise ValueError("Source and destination warehouses must be different")
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    loan = StockLoan(
        loan_number=generate_loan_number(db),
        from_warehouse_id=from_warehouse_id,
        to_warehouse_id=to_warehouse_id,
        product_id=product_id,
        quantity_borrowed=quantity,
        quantity_returned=0,
        status=LoanStatus.active,
        expected_return_at=expected_return_at,
        note=note,
        created_by=user_id,
    )
    db.add(loan)
    db.flush()
    record_movement(
        db,
        product_id=product_id,
        warehouse_id=from_warehouse_id,
        movement_type=MovementType.loan_out,
        quantity=quantity,
        user_id=user_id,
        reference_type="stock_loan",
        reference_id=loan.id,
        note=note,
    )
    db.commit()
    db.refresh(loan)
    return loan


def return_loan(
    db: Session,
    loan_id: int,
    quantity_returned: int,
    user_id: int,
    note: str = "",
) -> StockLoan:
    if quantity_returned <= 0:
        raise ValueError("Returned quantity must be greater than zero")

    loan = db.get(StockLoan, loan_id)
    if not loan:
        raise ValueError("Loan not found")
    if loan.status in {LoanStatus.cancelled, LoanStatus.fully_returned}:
        raise ValueError("Loan is not returnable")

    remaining = loan.quantity_borrowed - loan.quantity_returned
    if quantity_returned > remaining:
        raise ValueError("Returned quantity exceeds remaining loan quantity")

    loan.quantity_returned += quantity_returned
    loan.status = (
        LoanStatus.fully_returned
        if loan.quantity_returned == loan.quantity_borrowed
        else LoanStatus.partial_returned
    )
    if loan.status == LoanStatus.fully_returned:
        loan.actual_return_at = datetime.now()

    record_movement(
        db,
        product_id=loan.product_id,
        warehouse_id=loan.from_warehouse_id,
        movement_type=MovementType.loan_return,
        quantity=quantity_returned,
        user_id=user_id,
        reference_type="stock_loan",
        reference_id=loan.id,
        note=note,
    )
    db.commit()
    db.refresh(loan)
    return loan


def cancel_loan(db: Session, loan_id: int, user_id: int) -> StockLoan:
    loan = db.get(StockLoan, loan_id)
    if not loan:
        raise ValueError("Loan not found")
    if loan.status != LoanStatus.active or loan.quantity_returned:
        raise ValueError("Only active loans without returns can be cancelled")

    record_movement(
        db,
        product_id=loan.product_id,
        warehouse_id=loan.from_warehouse_id,
        movement_type=MovementType.loan_return,
        quantity=loan.quantity_borrowed,
        user_id=user_id,
        reference_type="stock_loan",
        reference_id=loan.id,
        note="Cancel loan",
    )
    loan.status = LoanStatus.cancelled
    db.commit()
    db.refresh(loan)
    return loan


# ---------------------------------------------------------------------------
# Consignments (3PL 代管)
# ---------------------------------------------------------------------------

def create_consignment(
    db: Session,
    partner_id: int,
    warehouse_id: int,
    user_id: int,
    lines: list[dict],  # [{"product_id": int, "quantity_consigned": int}]
    note: str = "",
) -> Consignment:
    consignment = Consignment(
        consignment_number=generate_consignment_number(db),
        partner_id=partner_id,
        warehouse_id=warehouse_id,
        status=ConsignmentStatus.active,
        note=note,
        created_by=user_id,
    )
    db.add(consignment)
    db.flush()

    for line in lines:
        product_id = int(line["product_id"])
        quantity = int(line["quantity_consigned"])
        if quantity <= 0:
            raise ValueError("Consigned quantity must be greater than zero")
        db.add(ConsignmentLine(
            consignment_id=consignment.id,
            product_id=product_id,
            quantity_consigned=quantity,
            quantity_consumed=0,
        ))
        record_movement(
            db,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type=MovementType.consign_in,
            quantity=quantity,
            user_id=user_id,
            reference_type="consignment",
            reference_id=consignment.id,
            note=note,
        )

    db.commit()
    db.refresh(consignment)
    return consignment


def settle_consignment(db: Session, consignment_id: int, user_id: int) -> Consignment:
    consignment = db.get(Consignment, consignment_id)
    if not consignment:
        raise ValueError("Consignment not found")
    if consignment.status != ConsignmentStatus.active:
        raise ValueError("Only active consignments can be settled")

    for line in consignment.lines:
        remaining = line.quantity_consigned - line.quantity_consumed
        if remaining > 0:
            record_movement(
                db,
                product_id=line.product_id,
                warehouse_id=consignment.warehouse_id,
                movement_type=MovementType.consign_out,
                quantity=remaining,
                user_id=user_id,
                reference_type="consignment",
                reference_id=consignment.id,
                note="Settle consignment",
            )
            line.quantity_consumed += remaining

    consignment.status = ConsignmentStatus.settled
    db.commit()
    db.refresh(consignment)
    return consignment


def cancel_consignment(db: Session, consignment_id: int, user_id: int) -> Consignment:
    consignment = db.get(Consignment, consignment_id)
    if not consignment:
        raise ValueError("Consignment not found")
    if consignment.status != ConsignmentStatus.active:
        raise ValueError("Only active consignments can be cancelled")

    for line in consignment.lines:
        remaining = line.quantity_consigned - line.quantity_consumed
        if remaining != line.quantity_consigned:
            raise ValueError("Consignments with consumed quantities cannot be cancelled")
        record_movement(
            db,
            product_id=line.product_id,
            warehouse_id=consignment.warehouse_id,
            movement_type=MovementType.consign_out,
            quantity=line.quantity_consigned,
            user_id=user_id,
            reference_type="consignment",
            reference_id=consignment.id,
            note="Cancel consignment",
        )

    consignment.status = ConsignmentStatus.cancelled
    db.commit()
    db.refresh(consignment)
    return consignment
