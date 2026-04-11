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
from app.models import Partner, PartnerType, User

router = APIRouter(prefix="/partners", tags=["partners"])
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()


@router.get("")
def list_partners(
    request: Request,
    page: int = 1,
    search: str = "",
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    per_page = settings.page_size
    stmt = select(Partner)
    count_stmt = select(func.count()).select_from(Partner)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(Partner.name.ilike(pattern))
        count_stmt = count_stmt.where(Partner.name.ilike(pattern))
    total = db.scalar(count_stmt) or 0
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    partners = db.scalars(
        stmt.order_by(Partner.name).offset((page - 1) * per_page).limit(per_page)
    ).all()
    return templates.TemplateResponse(
        request,
        "partners/list.html",
        tmpl_ctx(request, current_user, partners=partners, page=page,
                 total_pages=total_pages, total=total, search=search),
    )


@router.get("/new")
def new_partner_page(
    request: Request,
    current_user: User = Depends(require_admin),
):
    return templates.TemplateResponse(
        request,
        "partners/form.html",
        tmpl_ctx(request, current_user, partner=None, error=None),
    )


@router.post("/new")
async def create_partner(
    request: Request,
    name: str = Form(...),
    partner_type: str = Form("3pl"),
    contact_person: str = Form(""),
    email: str = Form(""),
    phone: str = Form(""),
    is_active: str = Form("on"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    partner = Partner(
        name=name.strip(),
        partner_type=PartnerType(partner_type),
        contact_person=contact_person.strip() or None,
        email=email.strip() or None,
        phone=phone.strip() or None,
        is_active=is_active == "on",
    )
    db.add(partner)
    try:
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        return templates.TemplateResponse(
            request,
            "partners/form.html",
            tmpl_ctx(request, current_user, partner=partner, error="Unable to create partner"),
            status_code=400,
        )
    flash(request, "Partner created")
    return RedirectResponse(url="/partners", status_code=303)


@router.get("/{partner_id}/edit")
def edit_partner_page(
    partner_id: int,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    partner = db.get(Partner, partner_id)
    if not partner:
        return RedirectResponse(url="/partners", status_code=303)
    return templates.TemplateResponse(
        request,
        "partners/form.html",
        tmpl_ctx(request, current_user, partner=partner, error=None),
    )


@router.post("/{partner_id}/edit")
async def edit_partner(
    partner_id: int,
    request: Request,
    name: str = Form(...),
    partner_type: str = Form("3pl"),
    contact_person: str = Form(""),
    email: str = Form(""),
    phone: str = Form(""),
    is_active: str = Form(""),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    _: None = Depends(validate_csrf),
):
    partner = db.get(Partner, partner_id)
    if not partner:
        return RedirectResponse(url="/partners", status_code=303)
    try:
        partner.name = name.strip()
        partner.partner_type = PartnerType(partner_type)
        partner.contact_person = contact_person.strip() or None
        partner.email = email.strip() or None
        partner.phone = phone.strip() or None
        partner.is_active = is_active == "on"
        db.commit()
    except (IntegrityError, ValueError):
        db.rollback()
        return templates.TemplateResponse(
            request,
            "partners/form.html",
            tmpl_ctx(request, current_user, partner=partner, error="Unable to update partner"),
            status_code=400,
        )
    flash(request, "Partner updated")
    return RedirectResponse(url="/partners", status_code=303)
