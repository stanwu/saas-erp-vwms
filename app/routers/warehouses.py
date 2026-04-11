import math

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import flash, require_admin, tmpl_ctx, validate_csrf
from app.models import User, Warehouse, WarehouseType

router = APIRouter(prefix="/warehouses", tags=["warehouses"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_warehouses(
    request: Request,
    page: int = 1,
    search: str = "",
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    stmt = select(Warehouse)
    count_stmt = select(func.count()).select_from(Warehouse)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(Warehouse.name.ilike(pattern))
        count_stmt = count_stmt.where(Warehouse.name.ilike(pattern))
    total = db.scalar(count_stmt) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    warehouses = db.scalars(
        stmt.order_by(Warehouse.parent_id.is_not(None), Warehouse.name)
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    return templates.TemplateResponse(
        request,
        "warehouses/list.html",
        tmpl_ctx(request, current_user, warehouses=warehouses, page=page,
                 total_pages=total_pages, total=total, search=search),
    )


@router.get("/new")
def new_warehouse_page(
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    parent_choices = db.scalars(select(Warehouse).order_by(Warehouse.name)).all()
    return templates.TemplateResponse(
        request,
        "warehouses/form.html",
        tmpl_ctx(request, current_user, warehouse=None, parent_choices=parent_choices, error=None),
    )


@router.post("/new")
async def create_warehouse(
    request: Request,
    name: str = Form(...),
    location: str = Form(""),
    warehouse_type: str = Form("physical"),
    parent_id: str = Form(""),
    capacity: str = Form(""),
    is_active: str = Form("on"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    parent = int(parent_id) if parent_id else None
    cap = int(capacity) if capacity else None
    warehouse = Warehouse(
        name=name.strip(),
        location=location.strip() or None,
        warehouse_type=WarehouseType(warehouse_type),
        parent_id=parent,
        capacity=cap,
        is_active=is_active == "on",
    )
    db.add(warehouse)
    try:
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        parent_choices = db.scalars(select(Warehouse).order_by(Warehouse.name)).all()
        return templates.TemplateResponse(
            request,
            "warehouses/form.html",
            tmpl_ctx(request, current_user, warehouse=warehouse,
                     parent_choices=parent_choices, error="Unable to create warehouse"),
            status_code=400,
        )
    flash(request, "Warehouse created")
    return RedirectResponse(url="/warehouses", status_code=303)


@router.get("/{warehouse_id}")
def warehouse_detail(
    warehouse_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    warehouse = db.get(Warehouse, warehouse_id)
    if not warehouse:
        return RedirectResponse(url="/warehouses", status_code=303)
    stock_summary = warehouse.stock_levels
    return templates.TemplateResponse(
        request,
        "warehouses/detail.html",
        tmpl_ctx(request, current_user, warehouse=warehouse,
                 children=warehouse.children, stock_summary=stock_summary),
    )


@router.get("/{warehouse_id}/edit")
def edit_warehouse_page(
    warehouse_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    warehouse = db.get(Warehouse, warehouse_id)
    if not warehouse:
        return RedirectResponse(url="/warehouses", status_code=303)
    excluded_ids = {warehouse.id, *(child.id for child in warehouse.children)}
    parent_choices = db.scalars(
        select(Warehouse).where(Warehouse.id.not_in(excluded_ids)).order_by(Warehouse.name)
    ).all()
    return templates.TemplateResponse(
        request,
        "warehouses/form.html",
        tmpl_ctx(request, current_user, warehouse=warehouse,
                 parent_choices=parent_choices, error=None),
    )


@router.post("/{warehouse_id}/edit")
async def edit_warehouse(
    warehouse_id: int,
    request: Request,
    name: str = Form(...),
    location: str = Form(""),
    warehouse_type: str = Form("physical"),
    parent_id: str = Form(""),
    capacity: str = Form(""),
    is_active: str = Form(""),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    warehouse = db.get(Warehouse, warehouse_id)
    if not warehouse:
        return RedirectResponse(url="/warehouses", status_code=303)
    try:
        warehouse.name = name.strip()
        warehouse.location = location.strip() or None
        warehouse.warehouse_type = WarehouseType(warehouse_type)
        warehouse.parent_id = int(parent_id) if parent_id else None
        warehouse.capacity = int(capacity) if capacity else None
        warehouse.is_active = is_active == "on"
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        parent_choices = db.scalars(
            select(Warehouse).where(Warehouse.id != warehouse_id).order_by(Warehouse.name)
        ).all()
        return templates.TemplateResponse(
            request,
            "warehouses/form.html",
            tmpl_ctx(request, current_user, warehouse=warehouse,
                     parent_choices=parent_choices, error="Unable to update warehouse"),
            status_code=400,
        )
    flash(request, "Warehouse updated")
    return RedirectResponse(url=f"/warehouses/{warehouse_id}", status_code=303)
