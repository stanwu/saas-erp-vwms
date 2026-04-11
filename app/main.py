from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.bootstrap import init_db, seed_initial_data
from app.config import get_settings
from app.database import SessionLocal
from app.routers import (
    auth,
    consignments,
    dashboard,
    loans,
    movements,
    partners,
    products,
    stock,
    users,
    virtual_warehouses,
    warehouses,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    same_site="lax",
    https_only=settings.session_https_only,
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(warehouses.router)
app.include_router(virtual_warehouses.router)
app.include_router(products.router)
app.include_router(stock.router)
app.include_router(movements.router)
app.include_router(loans.router)
app.include_router(partners.router)
app.include_router(consignments.router)
app.include_router(users.router)
