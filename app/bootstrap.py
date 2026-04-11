from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import Base, engine
from app.models import Category, User, UserRole, Warehouse, WarehouseType
from app.security import hash_password


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_product_schema()


def ensure_product_schema() -> None:
    """Add lightweight SQLite columns for demo/dev databases created before migrations."""
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as conn:
        columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(products)").all()}
        if "expiry_warning_days" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE products ADD COLUMN expiry_warning_days INTEGER NOT NULL DEFAULT 0"
            )
        if "expiration_date" not in columns:
            conn.exec_driver_sql("ALTER TABLE products ADD COLUMN expiration_date DATE")
        if "storage_method" not in columns:
            conn.exec_driver_sql("ALTER TABLE products ADD COLUMN storage_method VARCHAR(128)")


def seed_initial_data(db: Session) -> None:
    settings = get_settings()

    # Admin user
    if not db.scalar(select(User).where(User.username == settings.admin_username)):
        db.add(User(
            username=settings.admin_username,
            password_hash=hash_password(settings.admin_password),
            role=UserRole.admin,
            is_active=True,
        ))

    # Default top-level warehouse
    if not db.scalar(select(Warehouse).where(Warehouse.name == "Main Warehouse")):
        db.add(Warehouse(
            name="Main Warehouse",
            location="Headquarters",
            warehouse_type=WarehouseType.physical,
            is_active=True,
        ))

    # Default category
    if not db.scalar(select(Category).where(Category.name == "General")):
        db.add(Category(name="General", description="General category"))

    db.commit()

    # Demo data (optional)
    settings2 = get_settings()
    if settings2.seed_demo_data:
        from app.demo_seed import seed_demo_data, should_seed_demo_data
        if should_seed_demo_data(db):
            seed_demo_data(db)
