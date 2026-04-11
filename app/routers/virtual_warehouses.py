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
from app.models import User, VirtualWarehouse, VirtualWarehouseMember, Warehouse
from app.services import calc_virtual_stock

router = APIRouter(prefix="/virtual-warehouses", tags=["virtual_warehouses"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_virtual_warehouses(
    request: Request,
    page: int = 1,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    total = db.scalar(select(func.count()).select_from(VirtualWarehouse)) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    vws = db.scalars(
        select(VirtualWarehouse).order_by(VirtualWarehouse.name)
        .offset((page - 1) * per_page).limit(per_page)
    ).all()
    return templates.TemplateResponse(
        request,
        "virtual_warehouses/list.html",
        tmpl_ctx(request, current_user, vws=vws, page=page, total_pages=total_pages, total=total),
    )


@router.get("/new")
def new_vw_page(
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    warehouse_choices = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    return templates.TemplateResponse(
        request,
        "virtual_warehouses/form.html",
        tmpl_ctx(request, current_user, vw=None, warehouse_choices=warehouse_choices, error=None),
    )


@router.post("/new")
async def create_vw(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    is_active: str = Form("on"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    vw = VirtualWarehouse(name=name.strip(), description=description.strip() or None,
                          is_active=is_active == "on")
    db.add(vw)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        warehouse_choices = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
        return templates.TemplateResponse(
            request,
            "virtual_warehouses/form.html",
            tmpl_ctx(request, current_user, vw=vw, warehouse_choices=warehouse_choices,
                     error="Unable to create virtual warehouse"),
            status_code=400,
        )
    flash(request, "Virtual warehouse created")
    return RedirectResponse(url="/virtual-warehouses", status_code=303)


@router.get("/{vw_id}")
def vw_detail(
    vw_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    vw = db.get(VirtualWarehouse, vw_id)
    if not vw:
        return RedirectResponse(url="/virtual-warehouses", status_code=303)
    virtual_stock = calc_virtual_stock(db, vw_id)
    return templates.TemplateResponse(
        request,
        "virtual_warehouses/detail.html",
        tmpl_ctx(request, current_user, vw=vw, members=vw.members, virtual_stock=virtual_stock),
    )


@router.get("/{vw_id}/edit")
def edit_vw_page(
    vw_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    vw = db.get(VirtualWarehouse, vw_id)
    if not vw:
        return RedirectResponse(url="/virtual-warehouses", status_code=303)
    warehouse_choices = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    return templates.TemplateResponse(
        request,
        "virtual_warehouses/form.html",
        tmpl_ctx(request, current_user, vw=vw, warehouse_choices=warehouse_choices, error=None),
    )


@router.post("/{vw_id}/edit")
async def edit_vw(
    vw_id: int,
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    is_active: str = Form(""),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    vw = db.get(VirtualWarehouse, vw_id)
    if not vw:
        return RedirectResponse(url="/virtual-warehouses", status_code=303)
    try:
        vw.name = name.strip()
        vw.description = description.strip() or None
        vw.is_active = is_active == "on"
        db.commit()
    except IntegrityError:
        db.rollback()
        warehouse_choices = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
        return templates.TemplateResponse(
            request,
            "virtual_warehouses/form.html",
            tmpl_ctx(request, current_user, vw=vw, warehouse_choices=warehouse_choices,
                     error="Unable to update virtual warehouse"),
            status_code=400,
        )
    flash(request, "Virtual warehouse updated")
    return RedirectResponse(url=f"/virtual-warehouses/{vw_id}", status_code=303)


@router.post("/{vw_id}/members/add")
async def add_member(
    vw_id: int,
    request: Request,
    warehouse_id: int = Form(...),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    db.add(VirtualWarehouseMember(virtual_warehouse_id=vw_id, warehouse_id=warehouse_id))
    try:
        db.commit()
        flash(request, "Member added")
    except IntegrityError:
        db.rollback()
        flash(request, "Warehouse is already a member", "warning")
    return RedirectResponse(url=f"/virtual-warehouses/{vw_id}", status_code=303)


@router.post("/{vw_id}/members/{warehouse_id}/remove")
async def remove_member(
    vw_id: int,
    warehouse_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    member = db.scalar(select(VirtualWarehouseMember).where(
        VirtualWarehouseMember.virtual_warehouse_id == vw_id,
        VirtualWarehouseMember.warehouse_id == warehouse_id,
    ))
    if member:
        db.delete(member)
        db.commit()
        flash(request, "Member removed")
    return RedirectResponse(url=f"/virtual-warehouses/{vw_id}", status_code=303)
