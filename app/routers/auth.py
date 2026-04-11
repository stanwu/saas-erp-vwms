from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import flash, get_current_user, tmpl_ctx, validate_csrf
from app.i18n import SUPPORTED_LANGS
from app.models import User
from app.services import authenticate_user

router = APIRouter(tags=["auth"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def root():
    return RedirectResponse(url="/dashboard", status_code=303)


@router.get("/login")
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return templates.TemplateResponse(
        request,
        "auth/login.html",
        tmpl_ctx(request, error=None),
    )


@router.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, username.strip(), password)
    if not user:
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            tmpl_ctx(request, error="Invalid username or password"),
            status_code=400,
        )

    request.session.clear()
    request.session["user_id"] = user.id
    flash(request, "Logged in successfully")
    return RedirectResponse(url="/dashboard", status_code=303)


@router.post("/logout")
async def logout(
    request: Request,
    _: None = Depends(validate_csrf),
):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


@router.get("/lang/{lang}")
def set_language(lang: str, request: Request):
    if lang in SUPPORTED_LANGS:
        request.session["lang"] = lang
    return RedirectResponse(url=request.headers.get("referer", "/dashboard"), status_code=303)
