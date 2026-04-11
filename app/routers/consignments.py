import math

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import flash, get_current_user, require_manager_or_admin, tmpl_ctx, validate_csrf
from app.models import (
    Consignment, ConsignmentLine, ConsignmentStatus, MovementType,
    Partner, Product, User, UserRole, Warehouse,
)
from app import services
from app.services import record_movement

router = APIRouter(prefix="/consignments", tags=["consignments"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_consignments(
    request: Request,
    page: int = 1,
    status: str = "",
    partner_id: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    stmt = select(Consignment)
    count_stmt = select(func.count()).select_from(Consignment)
    if current_user.role == UserRole.partner:
        stmt = stmt.where(Consignment.partner_id == current_user.partner_id)
        count_stmt = count_stmt.where(Consignment.partner_id == current_user.partner_id)
    elif partner_id:
        stmt = stmt.where(Consignment.partner_id == int(partner_id))
        count_stmt = count_stmt.where(Consignment.partner_id == int(partner_id))
    if status:
        stmt = stmt.where(Consignment.status == ConsignmentStatus(status))
        count_stmt = count_stmt.where(Consignment.status == ConsignmentStatus(status))
    total = db.scalar(count_stmt) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    consignments = db.scalars(
        stmt.order_by(Consignment.created_at.desc())
        .offset((page - 1) * per_page).limit(per_page)
    ).all()
    partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
    return templates.TemplateResponse(
        request,
        "consignments/list.html",
        tmpl_ctx(
            request, current_user,
            consignments=consignments,
            partners=partners,
            statuses=list(ConsignmentStatus),
            selected_status=status,
            selected_partner_id=partner_id,
            page=page, total_pages=total_pages, total=total,
        ),
    )


@router.get("/new")
def new_consignment_page(
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
    warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.sku)).all()
    return templates.TemplateResponse(
        request,
        "consignments/form.html",
        tmpl_ctx(request, current_user, partners=partners, warehouses=warehouses,
                 products=products, error=None),
    )


@router.post("/new")
async def create_consignment(
    request: Request,
    partner_id: int = Form(...),
    warehouse_id: int = Form(...),
    note: str = Form(""),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    try:
        consignment = services.create_consignment(
            db,
            partner_id=partner_id,
            warehouse_id=warehouse_id,
            user_id=current_user.id,
            lines=[],
            note=note,
        )
    except ValueError as exc:
        db.rollback()
        partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
        warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
        products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.sku)).all()
        return templates.TemplateResponse(
            request,
            "consignments/form.html",
            tmpl_ctx(request, current_user, partners=partners, warehouses=warehouses,
                     products=products, error=str(exc)),
            status_code=400,
        )
    flash(request, "Consignment created")
    return RedirectResponse(url=f"/consignments/{consignment.id}", status_code=303)


@router.get("/{consignment_id}")
def consignment_detail(
    consignment_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consignment = db.get(Consignment, consignment_id)
    if not consignment:
        return RedirectResponse(url="/consignments", status_code=303)
    if current_user.role == UserRole.partner and consignment.partner_id != current_user.partner_id:
        return RedirectResponse(url="/consignments", status_code=303)
    products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.sku)).all()
    return templates.TemplateResponse(
        request,
        "consignments/detail.html",
        tmpl_ctx(request, current_user, consignment=consignment, products=products),
    )


@router.post("/{consignment_id}/lines/add")
async def add_consignment_line(
    consignment_id: int,
    request: Request,
    product_id: int = Form(...),
    quantity_consigned: int = Form(...),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    consignment = db.get(Consignment, consignment_id)
    if not consignment or consignment.status != ConsignmentStatus.active:
        return RedirectResponse(url="/consignments", status_code=303)
    try:
        line = db.scalar(select(ConsignmentLine).where(
            ConsignmentLine.consignment_id == consignment_id,
            ConsignmentLine.product_id == product_id,
        ))
        if line:
            line.quantity_consigned += quantity_consigned
        else:
            db.add(ConsignmentLine(
                consignment_id=consignment_id,
                product_id=product_id,
                quantity_consigned=quantity_consigned,
                quantity_consumed=0,
            ))
        record_movement(
            db,
            product_id=product_id,
            warehouse_id=consignment.warehouse_id,
            movement_type=MovementType.consign_in,
            quantity=quantity_consigned,
            user_id=current_user.id,
            reference_type="consignment",
            reference_id=consignment.id,
            note="Add consignment line",
        )
        db.commit()
        flash(request, "Consignment line added")
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url=f"/consignments/{consignment_id}", status_code=303)


@router.post("/{consignment_id}/settle")
async def settle_consignment(
    consignment_id: int,
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    try:
        services.settle_consignment(db, consignment_id, current_user.id)
        flash(request, "Consignment settled")
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url=f"/consignments/{consignment_id}", status_code=303)


@router.post("/{consignment_id}/cancel")
async def cancel_consignment(
    consignment_id: int,
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    try:
        services.cancel_consignment(db, consignment_id, current_user.id)
        flash(request, "Consignment cancelled")
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url=f"/consignments/{consignment_id}", status_code=303)
