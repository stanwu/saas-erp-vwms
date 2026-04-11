import math
from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import flash, get_current_user, require_manager_or_admin, tmpl_ctx, validate_csrf
from app.models import LoanStatus, Product, StockLoan, User, UserRole, Warehouse
from app import services

router = APIRouter(prefix="/loans", tags=["loans"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_loans(
    request: Request,
    page: int = 1,
    status: str = "",
    warehouse_id: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    stmt = select(StockLoan)
    count_stmt = select(func.count()).select_from(StockLoan)
    if current_user.role == UserRole.partner:
        stmt = stmt.where(StockLoan.id == -1)
        count_stmt = count_stmt.where(StockLoan.id == -1)
    if status:
        stmt = stmt.where(StockLoan.status == LoanStatus(status))
        count_stmt = count_stmt.where(StockLoan.status == LoanStatus(status))
    if warehouse_id:
        wid = int(warehouse_id)
        stmt = stmt.where(or_(StockLoan.from_warehouse_id == wid, StockLoan.to_warehouse_id == wid))
        count_stmt = count_stmt.where(or_(StockLoan.from_warehouse_id == wid, StockLoan.to_warehouse_id == wid))
    total = db.scalar(count_stmt) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    loans = db.scalars(
        stmt.order_by(StockLoan.created_at.desc())
        .offset((page - 1) * per_page).limit(per_page)
    ).all()
    warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    return templates.TemplateResponse(
        request,
        "loans/list.html",
        tmpl_ctx(
            request, current_user,
            loans=loans,
            warehouses=warehouses,
            loan_statuses=list(LoanStatus),
            selected_status=status,
            selected_warehouse_id=warehouse_id,
            now=datetime.now(),
            page=page, total_pages=total_pages, total=total,
        ),
    )


@router.get("/new")
def new_loan_page(
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.sku)).all()
    warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    return templates.TemplateResponse(
        request,
        "loans/form.html",
        tmpl_ctx(request, current_user, products=products, warehouses=warehouses, error=None),
    )


@router.post("/new")
async def create_loan(
    request: Request,
    from_warehouse_id: int = Form(...),
    to_warehouse_id: int = Form(...),
    product_id: int = Form(...),
    quantity: int = Form(...),
    expected_return_at: str = Form(""),
    note: str = Form(""),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    try:
        expected_at = datetime.fromisoformat(expected_return_at) if expected_return_at else None
        loan = services.create_loan(
            db,
            from_warehouse_id=from_warehouse_id,
            to_warehouse_id=to_warehouse_id,
            product_id=product_id,
            quantity=quantity,
            user_id=current_user.id,
            expected_return_at=expected_at,
            note=note,
        )
    except ValueError as exc:
        db.rollback()
        products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.sku)).all()
        warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
        return templates.TemplateResponse(
            request,
            "loans/form.html",
            tmpl_ctx(request, current_user, products=products, warehouses=warehouses, error=str(exc)),
            status_code=400,
        )
    flash(request, "Loan created")
    return RedirectResponse(url=f"/loans/{loan.id}", status_code=303)


@router.get("/{loan_id}")
def loan_detail(
    loan_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loan = db.get(StockLoan, loan_id)
    if not loan:
        return RedirectResponse(url="/loans", status_code=303)
    return templates.TemplateResponse(
        request,
        "loans/detail.html",
        tmpl_ctx(request, current_user, loan=loan),
    )


@router.post("/{loan_id}/return")
async def return_loan(
    loan_id: int,
    request: Request,
    quantity_returned: int = Form(...),
    note: str = Form(""),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    try:
        services.return_loan(db, loan_id, quantity_returned, current_user.id, note)
        flash(request, "Loan returned")
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url=f"/loans/{loan_id}", status_code=303)


@router.post("/{loan_id}/cancel")
async def cancel_loan(
    loan_id: int,
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    try:
        services.cancel_loan(db, loan_id, current_user.id)
        flash(request, "Loan cancelled")
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url=f"/loans/{loan_id}", status_code=303)
