from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, tmpl_ctx
from app.models import (
    Consignment, ConsignmentStatus, InventoryMovement, LoanStatus,
    Product, StockLevel, StockLoan, User,
)

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard")
def dashboard(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product_count = db.scalar(select(func.count()).select_from(Product)) or 0
    total_movements = db.scalar(select(func.count()).select_from(InventoryMovement)) or 0
    low_stock = db.execute(
        select(Product, StockLevel)
        .join(Product)
        .where(StockLevel.quantity <= Product.reorder_point)
        .order_by(StockLevel.quantity.asc())
        .limit(10)
    ).all()
    active_loans = db.scalar(
        select(func.count()).select_from(StockLoan).where(
            StockLoan.status.in_([LoanStatus.active, LoanStatus.partial_returned])
        )
    ) or 0
    overdue_loans = db.scalars(
        select(StockLoan)
        .where(
            StockLoan.status.in_([LoanStatus.active, LoanStatus.partial_returned]),
            StockLoan.expected_return_at.is_not(None),
            StockLoan.expected_return_at < datetime.now(),
        )
        .order_by(StockLoan.expected_return_at.asc())
        .limit(10)
    ).all()
    active_consignments = db.scalar(
        select(func.count()).select_from(Consignment).where(
            Consignment.status == ConsignmentStatus.active
        )
    ) or 0
    recent_movements = db.scalars(
        select(InventoryMovement).order_by(InventoryMovement.created_at.desc()).limit(10)
    ).all()
    return templates.TemplateResponse(
        request,
        "dashboard/index.html",
        tmpl_ctx(
            request,
            current_user,
            product_count=product_count,
            total_movements=total_movements,
            low_stock=low_stock,
            active_loans=active_loans,
            overdue_loans=overdue_loans,
            active_consignments=active_consignments,
            recent_movements=recent_movements,
        ),
    )
