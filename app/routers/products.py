import math
from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import flash, require_manager_or_admin, tmpl_ctx, validate_csrf
from app.models import Category, Product, User

router = APIRouter(prefix="/products", tags=["products"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_products(
    request: Request,
    page: int = 1,
    search: str = "",
    category_id: str = "",
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    stmt = select(Product)
    count_stmt = select(func.count()).select_from(Product)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where((Product.sku.ilike(pattern)) | (Product.name.ilike(pattern)))
        count_stmt = count_stmt.where((Product.sku.ilike(pattern)) | (Product.name.ilike(pattern)))
    if category_id:
        stmt = stmt.where(Product.category_id == int(category_id))
        count_stmt = count_stmt.where(Product.category_id == int(category_id))
    total = db.scalar(count_stmt) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    products = db.scalars(
        stmt.order_by(Product.sku).offset((page - 1) * per_page).limit(per_page)
    ).all()
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return templates.TemplateResponse(
        request,
        "products/list.html",
        tmpl_ctx(request, current_user, products=products, categories=categories,
                 page=page, total_pages=total_pages, total=total,
                 search=search, category_id=category_id),
    )


@router.get("/new")
def new_product_page(
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return templates.TemplateResponse(
        request,
        "products/form.html",
        tmpl_ctx(request, current_user, product=None, categories=categories, error=None),
    )


@router.post("/new")
async def create_product(
    request: Request,
    sku: str = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    category_id: str = Form(""),
    unit: str = Form("pcs"),
    cost_price: str = Form("0"),
    reorder_point: str = Form("0"),
    expiry_warning_days: str = Form("0"),
    expiration_date: str = Form(""),
    storage_method: str = Form(""),
    is_active: str = Form("on"),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    product = Product(
        sku=sku.strip(),
        name=name.strip(),
        description=description.strip() or None,
        category_id=int(category_id) if category_id else None,
        unit=unit.strip() or "pcs",
        cost_price=float(cost_price or 0),
        reorder_point=int(reorder_point or 0),
        expiry_warning_days=int(expiry_warning_days or 0),
        expiration_date=date.fromisoformat(expiration_date) if expiration_date else None,
        storage_method=storage_method.strip() or None,
        is_active=is_active == "on",
    )
    db.add(product)
    try:
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        categories = db.scalars(select(Category).order_by(Category.name)).all()
        return templates.TemplateResponse(
            request,
            "products/form.html",
            tmpl_ctx(request, current_user, product=product,
                     categories=categories, error="Unable to create product"),
            status_code=400,
        )
    flash(request, "Product created")
    return RedirectResponse(url="/products", status_code=303)


@router.get("/{product_id}")
def product_detail(
    product_id: int,
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        return RedirectResponse(url="/products", status_code=303)
    recent_movements = sorted(product.movements, key=lambda item: item.created_at, reverse=True)[:10]
    return templates.TemplateResponse(
        request,
        "products/detail.html",
        tmpl_ctx(request, current_user, product=product, stock_levels=product.stock_levels,
                 recent_movements=recent_movements),
    )


@router.get("/{product_id}/edit")
def edit_product_page(
    product_id: int,
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        return RedirectResponse(url="/products", status_code=303)
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return templates.TemplateResponse(
        request,
        "products/form.html",
        tmpl_ctx(request, current_user, product=product, categories=categories, error=None),
    )


@router.post("/{product_id}/edit")
async def edit_product(
    product_id: int,
    request: Request,
    sku: str = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    category_id: str = Form(""),
    unit: str = Form("pcs"),
    cost_price: str = Form("0"),
    reorder_point: str = Form("0"),
    expiry_warning_days: str = Form("0"),
    expiration_date: str = Form(""),
    storage_method: str = Form(""),
    is_active: str = Form(""),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    product = db.get(Product, product_id)
    if not product:
        return RedirectResponse(url="/products", status_code=303)
    try:
        product.sku = sku.strip()
        product.name = name.strip()
        product.description = description.strip() or None
        product.category_id = int(category_id) if category_id else None
        product.unit = unit.strip() or "pcs"
        product.cost_price = float(cost_price or 0)
        product.reorder_point = int(reorder_point or 0)
        product.expiry_warning_days = int(expiry_warning_days or 0)
        product.expiration_date = date.fromisoformat(expiration_date) if expiration_date else None
        product.storage_method = storage_method.strip() or None
        product.is_active = is_active == "on"
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        categories = db.scalars(select(Category).order_by(Category.name)).all()
        return templates.TemplateResponse(
            request,
            "products/form.html",
            tmpl_ctx(request, current_user, product=product,
                     categories=categories, error="Unable to update product"),
            status_code=400,
        )
    flash(request, "Product updated")
    return RedirectResponse(url=f"/products/{product_id}", status_code=303)


# Categories sub-router
@router.get("/categories/list")
def list_categories(
    request: Request,
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
):
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return templates.TemplateResponse(
        request,
        "products/categories.html",
        tmpl_ctx(request, current_user, categories=categories),
    )


@router.post("/categories/new")
async def create_category(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    db.add(Category(name=name.strip(), description=description.strip() or None))
    try:
        db.commit()
        flash(request, "Category created")
    except IntegrityError:
        db.rollback()
        flash(request, "Unable to create category", "danger")
    return RedirectResponse(url="/products/categories/list", status_code=303)
