from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from fastapi import Depends, Form, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.i18n import DEFAULT_LANG, get_translator
from app.models import User, UserRole


def _csrf_subject(request: Request) -> str:
    return str(request.session.get("user_id", "anonymous"))


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/login"})
    user = db.get(User, user_id)
    if not user or not user.is_active:
        request.session.clear()
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/login"})
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user


def require_manager_or_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in {UserRole.admin, UserRole.warehouse_manager}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager access required")
    return current_user


def generate_csrf_token(request: Request) -> str:
    settings = get_settings()
    s = URLSafeTimedSerializer(settings.csrf_secret)
    return s.dumps(_csrf_subject(request))


def validate_csrf(request: Request, csrf_token: str = Form(...)) -> None:
    settings = get_settings()
    s = URLSafeTimedSerializer(settings.csrf_secret)
    try:
        subject = s.loads(csrf_token, max_age=3600)
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")
    if subject != _csrf_subject(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")


def flash(request: Request, message: str, category: str = "success") -> None:
    messages = request.session.get("_flash", [])
    messages.append({"message": message, "category": category})
    request.session["_flash"] = messages


def get_flashed_messages(request: Request) -> list[dict]:
    return request.session.pop("_flash", [])


def get_lang(request: Request) -> str:
    return request.session.get("lang", DEFAULT_LANG)


def tmpl_ctx(request: Request, current_user=None, **kwargs) -> dict:
    """Build a standard template context with flash messages, CSRF token, and i18n."""
    lang = get_lang(request)
    return {
        "request": request,
        "current_user": current_user,
        "flash_messages": get_flashed_messages(request),
        "csrf_token": generate_csrf_token(request),
        "lang": lang,
        "t": get_translator(lang),
        **kwargs,
    }
