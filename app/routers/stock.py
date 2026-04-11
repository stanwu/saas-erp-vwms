import math

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, tmpl_ctx
from app.models import Product, StockLevel, User, VirtualWarehouse, Warehouse
from app.services import calc_virtual_stock

router = APIRouter(prefix="/stock", tags=["stock"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def stock_view(
    request: Request,
    page: int = 1,
    warehouse_id: str = "",
    vw_id: str = "",
    search: str = "",
    low_stock_only: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    warehouses = db.scalars(select(Warehouse).where(Warehouse.is_active.is_(True)).order_by(Warehouse.name)).all()
    virtual_warehouses = db.scalars(
        select(VirtualWarehouse).where(VirtualWarehouse.is_active.is_(True)).order_by(VirtualWarehouse.name)
    ).all()
    per_page = settings.page_size

    if vw_id:
        all_rows = [
            {
                "product": row["product"],
                "warehouse": None,
                "warehouse_id": None,
                "quantity": row["total_qty"],
                "updated_at": None,
            }
            for row in calc_virtual_stock(db, int(vw_id))
        ]
        if search:
            term = search.lower()
            all_rows = [
                row for row in all_rows
                if term in row["product"].sku.lower() or term in row["product"].name.lower()
            ]
        if low_stock_only:
            all_rows = [
                row for row in all_rows
                if row["quantity"] <= row["product"].reorder_point
            ]
    else:
        stmt = select(StockLevel).join(Product)
        count_stmt = select(func.count()).select_from(StockLevel).join(Product)
        if warehouse_id:
            stmt = stmt.where(StockLevel.warehouse_id == int(warehouse_id))
            count_stmt = count_stmt.where(StockLevel.warehouse_id == int(warehouse_id))
        if search:
            pattern = f"%{search}%"
            stmt = stmt.where((Product.sku.ilike(pattern)) | (Product.name.ilike(pattern)))
            count_stmt = count_stmt.where((Product.sku.ilike(pattern)) | (Product.name.ilike(pattern)))
        if low_stock_only:
            stmt = stmt.where(StockLevel.quantity <= Product.reorder_point)
            count_stmt = count_stmt.where(StockLevel.quantity <= Product.reorder_point)
        all_rows = [
            {
                "product": sl.product,
                "warehouse": sl.warehouse,
                "warehouse_id": sl.warehouse_id,
                "quantity": sl.quantity,
                "updated_at": sl.updated_at,
            }
            for sl in db.scalars(stmt.order_by(Product.sku)).all()
        ]

    total = len(all_rows)
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    stock_rows = all_rows[(page - 1) * per_page:page * per_page]
    return templates.TemplateResponse(
        request,
        "stock/list.html",
        tmpl_ctx(
            request, current_user,
            stock_rows=stock_rows,
            warehouses=warehouses,
            virtual_warehouses=virtual_warehouses,
            selected_warehouse_id=warehouse_id,
            selected_vw_id=vw_id,
            search=search,
            low_stock_only=low_stock_only,
            page=page,
            total_pages=total_pages,
            total=total,
        ),
    )
