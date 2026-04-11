"""Seed the local database with richer demo data for screenshots and README examples."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.bootstrap import init_db, seed_initial_data
from app.database import SessionLocal
from app.demo_seed import seed_demo_data
from app.models import (
    Category,
    Consignment,
    InventoryMovement,
    Partner,
    Product,
    StockLoan,
    User,
    VirtualWarehouse,
    Warehouse,
)


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
        seed_demo_data(db)
        counts = {
            "users": db.query(User).count(),
            "categories": db.query(Category).count(),
            "warehouses": db.query(Warehouse).count(),
            "virtual_warehouses": db.query(VirtualWarehouse).count(),
            "products": db.query(Product).count(),
            "movements": db.query(InventoryMovement).count(),
            "loans": db.query(StockLoan).count(),
            "partners": db.query(Partner).count(),
            "consignments": db.query(Consignment).count(),
        }
        print("Demo data ready:")
        for key, value in counts.items():
            print(f"  {key}: {value}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
