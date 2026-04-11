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
from app.models import Partner, User, UserRole, Warehouse
from app.security import hash_password

router = APIRouter(prefix="/users", tags=["users"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_users(
    request: Request,
    page: int = 1,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    total = db.scalar(select(func.count()).select_from(User)) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    users = db.scalars(
        select(User).order_by(User.username).offset((page - 1) * per_page).limit(per_page)
    ).all()
    return templates.TemplateResponse(
        request,
        "users/list.html",
        tmpl_ctx(request, current_user, users=users, page=page, total_pages=total_pages, total=total),
    )


@router.get("/new")
def new_user_page(
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
    return templates.TemplateResponse(
        request,
        "users/form.html",
        tmpl_ctx(request, current_user, user=None, roles=list(UserRole),
                 warehouses=warehouses, partners=partners, error=None),
    )


@router.post("/new")
async def create_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form("staff"),
    assigned_warehouse_id: str = Form(""),
    partner_id: str = Form(""),
    is_active: str = Form("on"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    user = User(
        username=username.strip(),
        password_hash=hash_password(password),
        role=UserRole(role),
        assigned_warehouse_id=int(assigned_warehouse_id) if assigned_warehouse_id else None,
        partner_id=int(partner_id) if partner_id else None,
        is_active=is_active == "on",
    )
    db.add(user)
    try:
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
        partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
        return templates.TemplateResponse(
            request,
            "users/form.html",
            tmpl_ctx(request, current_user, user=user, roles=list(UserRole),
                     warehouses=warehouses, partners=partners, error="Unable to create user"),
            status_code=400,
        )
    flash(request, "User created")
    return RedirectResponse(url="/users", status_code=303)


@router.get("/{user_id}/edit")
def edit_user_page(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        return RedirectResponse(url="/users", status_code=303)
    warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
    return templates.TemplateResponse(
        request,
        "users/form.html",
        tmpl_ctx(request, current_user, user=user, roles=list(UserRole),
                 warehouses=warehouses, partners=partners, error=None),
    )


@router.post("/{user_id}/edit")
async def edit_user(
    user_id: int,
    request: Request,
    username: str = Form(...),
    password: str = Form(""),
    role: str = Form("staff"),
    assigned_warehouse_id: str = Form(""),
    partner_id: str = Form(""),
    is_active: str = Form(""),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    user = db.get(User, user_id)
    if not user:
        return RedirectResponse(url="/users", status_code=303)
    try:
        user.username = username.strip()
        if password:
            user.password_hash = hash_password(password)
        user.role = UserRole(role)
        user.assigned_warehouse_id = int(assigned_warehouse_id) if assigned_warehouse_id else None
        user.partner_id = int(partner_id) if partner_id else None
        user.is_active = is_active == "on"
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
        partners = db.scalars(select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)).all()
        return templates.TemplateResponse(
            request,
            "users/form.html",
            tmpl_ctx(request, current_user, user=user, roles=list(UserRole),
                     warehouses=warehouses, partners=partners, error="Unable to update user"),
            status_code=400,
        )
    flash(request, "User updated")
    return RedirectResponse(url="/users", status_code=303)
