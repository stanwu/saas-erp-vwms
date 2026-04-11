"""Demo seed — populates the DB with sample data for development/demo purposes."""
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Consignment, Category, InventoryMovement, MovementType, Partner, PartnerType,
    Product, StockLevel, StockLoan, User, UserRole, VirtualWarehouse,
    VirtualWarehouseMember, Warehouse, WarehouseType,
)
from app.security import hash_password
from app import services


def should_seed_demo_data(db: Session) -> bool:
    checks = [
        select(Product).where(Product.sku == "VWMS-DEMO-001"),
        select(StockLoan).where(StockLoan.note == "DEMO active overdue loan"),
        select(Consignment).where(Consignment.note == "DEMO active 3PL consignment"),
        select(InventoryMovement).where(InventoryMovement.note == "DEMO manual stock-out"),
    ]
    return any(db.scalar(stmt) is None for stmt in checks)


def _get_or_create_category(db: Session, name: str, description: str = "") -> Category:
    category = db.scalar(select(Category).where(Category.name == name))
    if category is None:
        category = Category(name=name, description=description)
        db.add(category)
        db.flush()
    return category


def _get_or_create_warehouse(
    db: Session,
    name: str,
    location: str,
    capacity: int,
    parent: Warehouse | None = None,
) -> Warehouse:
    warehouse = db.scalar(select(Warehouse).where(Warehouse.name == name))
    if warehouse is None:
        warehouse = Warehouse(
            name=name,
            location=location,
            warehouse_type=WarehouseType.physical,
            parent_id=parent.id if parent else None,
            capacity=capacity,
            is_active=True,
        )
        db.add(warehouse)
        db.flush()
    return warehouse


def _get_or_create_partner(
    db: Session,
    name: str,
    partner_type: PartnerType,
    contact_person: str,
    email: str,
    phone: str,
) -> Partner:
    partner = db.scalar(select(Partner).where(Partner.name == name))
    if partner is None:
        partner = Partner(
            name=name,
            partner_type=partner_type,
            contact_person=contact_person,
            email=email,
            phone=phone,
            is_active=True,
        )
        db.add(partner)
        db.flush()
    return partner


def _get_or_create_product(
    db: Session,
    sku: str,
    name: str,
    category: Category,
    unit: str,
    cost_price: float,
    reorder_point: int,
    expiry_warning_days: int,
    expiration_date: date | None,
    storage_method: str,
) -> Product:
    product = db.scalar(select(Product).where(Product.sku == sku))
    if product is None:
        product = Product(
            sku=sku,
            name=name,
            category=category,
            unit=unit,
            cost_price=cost_price,
            reorder_point=reorder_point,
            expiry_warning_days=expiry_warning_days,
            expiration_date=expiration_date,
            storage_method=storage_method,
            is_active=True,
        )
        db.add(product)
        db.flush()
    else:
        product.expiry_warning_days = expiry_warning_days
        product.expiration_date = expiration_date
        product.storage_method = storage_method
    return product


def _set_stock(db: Session, product: Product, warehouse: Warehouse, quantity: int) -> None:
    stock = db.scalar(select(StockLevel).where(
        StockLevel.product_id == product.id,
        StockLevel.warehouse_id == warehouse.id,
    ))
    if stock is None:
        db.add(StockLevel(product_id=product.id, warehouse_id=warehouse.id, quantity=quantity))
    elif stock.quantity == 0:
        stock.quantity = quantity


def _ensure_vw(db: Session, name: str, description: str, warehouses: list[Warehouse]) -> None:
    pool = db.scalar(select(VirtualWarehouse).where(VirtualWarehouse.name == name))
    if pool is None:
        pool = VirtualWarehouse(name=name, description=description, is_active=True)
        db.add(pool)
        db.flush()

    for warehouse in warehouses:
        exists = db.scalar(select(VirtualWarehouseMember).where(
            VirtualWarehouseMember.virtual_warehouse_id == pool.id,
            VirtualWarehouseMember.warehouse_id == warehouse.id,
        ))
        if exists is None:
            db.add(VirtualWarehouseMember(
                virtual_warehouse_id=pool.id,
                warehouse_id=warehouse.id,
            ))


def _ensure_user(
    db: Session,
    username: str,
    role: UserRole,
    warehouse: Warehouse | None = None,
    partner: Partner | None = None,
) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(
            username=username,
            password_hash=hash_password("password"),
            role=role,
            assigned_warehouse_id=warehouse.id if warehouse else None,
            partner_id=partner.id if partner else None,
            is_active=True,
        )
        db.add(user)
        db.flush()
    return user


def _ensure_manual_movement(
    db: Session,
    product: Product,
    warehouse: Warehouse,
    movement_type: MovementType,
    quantity: int,
    user: User,
    note: str,
) -> None:
    exists = db.scalar(select(InventoryMovement).where(InventoryMovement.note == note))
    if exists is not None:
        return
    services.record_movement(
        db,
        product_id=product.id,
        warehouse_id=warehouse.id,
        movement_type=movement_type,
        quantity=quantity,
        user_id=user.id,
        note=note,
    )


def _ensure_demo_loans(
    db: Session,
    admin: User,
    products: dict[str, Product],
    warehouses: dict[str, Warehouse],
) -> None:
    loan_specs = [
        (
            "DEMO active overdue loan",
            products["scanner"],
            warehouses["north"],
            warehouses["xinyi"],
            6,
            datetime.now() - timedelta(days=2),
            None,
        ),
        (
            "DEMO partial returned loan",
            products["rfid"],
            warehouses["central"],
            warehouses["south"],
            10,
            datetime.now() + timedelta(days=5),
            4,
        ),
        (
            "DEMO fully returned loan",
            products["cold_pack"],
            warehouses["south"],
            warehouses["north"],
            8,
            datetime.now() - timedelta(days=7),
            8,
        ),
        (
            "DEMO cancelled loan",
            products["tote"],
            warehouses["north"],
            warehouses["central"],
            5,
            datetime.now() + timedelta(days=10),
            "cancel",
        ),
    ]

    for note, product, source, target, quantity, expected_at, return_qty in loan_specs:
        if db.scalar(select(StockLoan).where(StockLoan.note == note)):
            continue
        loan = services.create_loan(
            db,
            from_warehouse_id=source.id,
            to_warehouse_id=target.id,
            product_id=product.id,
            quantity=quantity,
            user_id=admin.id,
            expected_return_at=expected_at,
            note=note,
        )
        if return_qty == "cancel":
            services.cancel_loan(db, loan.id, admin.id)
            loan.note = note
            db.commit()
        elif isinstance(return_qty, int):
            services.return_loan(db, loan.id, return_qty, admin.id, f"{note} return")
            loan.note = note
            db.commit()


def _ensure_demo_consignments(
    db: Session,
    admin: User,
    partners: dict[str, Partner],
    products: dict[str, Product],
    warehouses: dict[str, Warehouse],
) -> None:
    if db.scalar(select(Consignment).where(Consignment.note == "DEMO active 3PL consignment")) is None:
        services.create_consignment(
            db,
            partner_id=partners["fastship"].id,
            warehouse_id=warehouses["south"].id,
            user_id=admin.id,
            lines=[
                {"product_id": products["cold_pack"].id, "quantity_consigned": 16},
                {"product_id": products["label"].id, "quantity_consigned": 30},
            ],
            note="DEMO active 3PL consignment",
        )

    if db.scalar(select(Consignment).where(Consignment.note == "DEMO settled supplier consignment")) is None:
        consignment = services.create_consignment(
            db,
            partner_id=partners["supplier"].id,
            warehouse_id=warehouses["central"].id,
            user_id=admin.id,
            lines=[
                {"product_id": products["tote"].id, "quantity_consigned": 12},
                {"product_id": products["scanner"].id, "quantity_consigned": 4},
            ],
            note="DEMO settled supplier consignment",
        )
        services.settle_consignment(db, consignment.id, admin.id)


def seed_demo_data(db: Session) -> None:
    general = _get_or_create_category(db, "General", "General category")
    cold_chain = _get_or_create_category(db, "Cold Chain", "Temperature controlled goods")
    packaging = _get_or_create_category(db, "Packaging", "Reusable totes and labels")
    electronics = _get_or_create_category(db, "Electronics", "Warehouse devices and accessories")

    north = _get_or_create_warehouse(db, "North Regional Warehouse", "Taipei", 10000)
    xinyi = _get_or_create_warehouse(db, "Xinyi Micro Warehouse", "Taipei Xinyi", 1200, north)
    central = _get_or_create_warehouse(db, "Central Regional Warehouse", "Taichung", 8500)
    south = _get_or_create_warehouse(db, "South 3PL Node", "Kaohsiung", 5000)
    tainan = _get_or_create_warehouse(db, "Tainan Micro Warehouse", "Tainan", 900, south)

    products = {
        "scanner": _get_or_create_product(
            db, "VWMS-DEMO-001", "Barcode Scanner", electronics, "pcs", 120, 10,
            0, None, "Ambient dry shelf",
        ),
        "cold_pack": _get_or_create_product(
            db, "VWMS-DEMO-002", "Cold Pack", cold_chain, "box", 85, 20,
            14, date.today() + timedelta(days=9), "Chilled 2-8°C",
        ),
        "rfid": _get_or_create_product(
            db, "VWMS-DEMO-003", "RFID Label Roll", packaging, "roll", 40, 15,
            30, date.today() + timedelta(days=45), "Dry and shaded",
        ),
        "tote": _get_or_create_product(
            db, "VWMS-DEMO-004", "Returnable Tote", packaging, "pcs", 18, 30,
            0, None, "Stacked on pallet",
        ),
        "label": _get_or_create_product(
            db, "VWMS-DEMO-005", "Shipping Label", general, "pack", 9, 50,
            7, date.today() - timedelta(days=2), "Dry room, sealed package",
        ),
        "battery": _get_or_create_product(
            db, "VWMS-DEMO-006", "Scanner Battery", electronics, "pcs", 35, 12,
            60, date.today() + timedelta(days=120), "Room temp, avoid heat",
        ),
    }
    warehouses = {
        "north": north,
        "xinyi": xinyi,
        "central": central,
        "south": south,
        "tainan": tainan,
    }
    stock_matrix = {
        north: [80, 35, 100, 24, 180, 18],
        xinyi: [12, 8, 25, 9, 55, 4],
        central: [45, 28, 80, 75, 240, 16],
        south: [40, 60, 15, 35, 90, 14],
        tainan: [8, 11, 6, 18, 40, 3],
    }
    for warehouse, quantities in stock_matrix.items():
        for product, quantity in zip(products.values(), quantities, strict=True):
            _set_stock(db, product, warehouse, quantity)

    partners = {
        "fastship": _get_or_create_partner(
            db, "Demo 3PL Partner", PartnerType.logistics_3pl,
            "Alex Chen", "partner@example.com", "+886-2-1234-5678",
        ),
        "supplier": _get_or_create_partner(
            db, "Northwind Supplier", PartnerType.supplier,
            "Jamie Lin", "supplier@example.com", "+886-4-2222-3333",
        ),
        "hybrid": _get_or_create_partner(
            db, "Omni Logistics", PartnerType.both,
            "Morgan Wu", "omni@example.com", "+886-7-9876-5432",
        ),
    }

    _ensure_vw(db, "Greater Taipei Pool", "Aggregates regional and micro warehouse stock in Taipei.", [north, xinyi])
    _ensure_vw(db, "South Service Pool", "Aggregates southern 3PL and micro warehouse stock.", [south, tainan])
    _ensure_vw(db, "All Taiwan Demo Pool", "Nationwide demo stock pool.", list(warehouses.values()))

    admin = db.scalar(select(User).where(User.username == "admin"))
    manager = _ensure_user(db, "manager", UserRole.warehouse_manager, north)
    _ensure_user(db, "central_manager", UserRole.warehouse_manager, central)
    staff = _ensure_user(db, "staff", UserRole.staff)
    _ensure_user(db, "partner", UserRole.partner, partner=partners["fastship"])
    _ensure_user(db, "supplier_partner", UserRole.partner, partner=partners["supplier"])
    db.flush()
    actor = admin or manager or staff

    _ensure_manual_movement(db, products["scanner"], north, MovementType.in_, 25, actor, "DEMO manual stock-in")
    _ensure_manual_movement(db, products["label"], xinyi, MovementType.out, 5, actor, "DEMO manual stock-out")
    _ensure_manual_movement(db, products["battery"], tainan, MovementType.adjust_sub, 2, actor, "DEMO cycle count adjustment")
    _ensure_manual_movement(db, products["tote"], central, MovementType.adjust_add, 8, actor, "DEMO found stock adjustment")
    _ensure_manual_movement(db, products["rfid"], central, MovementType.transfer_out, 7, actor, "DEMO transfer out to south")
    _ensure_manual_movement(db, products["rfid"], south, MovementType.transfer_in, 7, actor, "DEMO transfer in from central")
    db.commit()

    _ensure_demo_loans(db, actor, products, warehouses)
    _ensure_demo_consignments(db, actor, partners, products, warehouses)
    db.commit()
