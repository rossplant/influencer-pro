"""TOTP, team invites, address-view log, admin view-as audit, and portal password reset.

Passkeys are not in this version.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
import uuid
from datetime import timedelta
from typing import Optional

import db
from models import utcnow


def _factors() -> list:
    if not hasattr(db, "memory_factors"):
        db.memory_factors = []
    return db.memory_factors


def _fernet():
    import auth
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(b"plantr-totp|" + auth._secret().encode("utf-8")).digest())
    return Fernet(key)


def _encrypt(secret: bytes) -> str:
    return _fernet().encrypt(secret).decode("utf-8")


def _decrypt(stored: str) -> bytes:
    return _fernet().decrypt(stored.encode("utf-8"))


def _secret_text(raw: bytes) -> str:
    return base64.b32encode(raw).decode("utf-8").rstrip("=")


def pending_secret(role: str, email: str) -> str:
    """The setup key, while the authenticator is not confirmed yet."""
    row = _find(role, email)
    if row is None or row.get("enabled"):
        return ""
    try:
        return _secret_text(_decrypt(row["secret_enc"]))
    except Exception:
        return ""


def otpauth_uri(email: str, secret: str) -> str:
    from urllib.parse import quote

    label = quote(email.strip().lower())
    issuer = quote("Plantr Collab")
    return f"otpauth://totp/{issuer}:{label}?secret={quote(secret)}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"


def qr_svg(data: str) -> str:
    import io

    import qrcode
    import qrcode.image.svg

    image = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, border=2)
    buffer = io.BytesIO()
    image.save(buffer)
    svg = buffer.getvalue().decode("utf-8")
    start = svg.find("<svg")
    return svg[start:] if start >= 0 else ""


def totp_code(secret: bytes, *, at: Optional[float] = None) -> str:
    counter = int((time.time() if at is None else at) // 30)
    digest = hmac.new(secret, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(number % 1_000_000).zfill(6)


def totp_matches(secret: bytes, code: str, *, at: Optional[float] = None) -> bool:
    moment = time.time() if at is None else at
    given = (code or "").strip().replace(" ", "")
    if len(given) < 6:
        return False
    for shift in (-30, 0, 30):
        if hmac.compare_digest(totp_code(secret, at=moment + shift), given[:6]):
            return True
    return False


def start_factor(role: str, email: str) -> dict:
    """Create a pending authenticator secret. It is not enabled until confirm."""
    secret = secrets.token_bytes(20)
    row = _upsert(role, email.strip().lower(), _encrypt(secret), [], enabled=False)
    return {"secret": _secret_text(secret), "id": row["id"]}


def confirm_factor(role: str, email: str, code: str) -> list[str]:
    row = _find(role, email)
    if row is None:
        raise ValueError("Set up an authenticator app first")
    if not totp_matches(_decrypt(row["secret_enc"]), code):
        raise ValueError("That code is not right")
    codes = [secrets.token_hex(4) for _ in range(8)]
    hashes = [hashlib.sha256(item.encode("utf-8")).hexdigest() for item in codes]
    _upsert(role, email.strip().lower(), row["secret_enc"], hashes, enabled=True)
    return codes


def factor_enabled(role: str, email: str) -> bool:
    row = _find(role, email)
    return bool(row and row.get("enabled"))


def code_ok(role: str, email: str, code: str) -> bool:
    row = _find(role, email)
    if row is None or not row.get("enabled"):
        return True
    if totp_matches(_decrypt(row["secret_enc"]), code or ""):
        return True
    digest = hashlib.sha256((code or "").strip().encode("utf-8")).hexdigest()
    hashes = list(row.get("recovery_hashes") or [])
    if digest not in hashes:
        return False
    hashes.remove(digest)
    _upsert(role, email, row["secret_enc"], hashes, enabled=True)
    return True


def enrolment_required(role: str) -> bool:
    """Suppliers, seller teammates, and admins. Creatrs stay optional except for payout changes."""
    return role in {"seller", "admin"}


def setup_required(role: str, email: str) -> bool:
    """True until this supplier, teammate, or admin has finished authenticator setup."""
    if not enrolment_required(role):
        return False
    return not factor_enabled(role, email)


def authenticator_exempt(path: str) -> bool:
    """Setup, recovery codes, sign-out, health, and static assets stay reachable."""
    if path == "/health" or path.startswith("/assets/"):
        return True
    if path.startswith("/seller/security") or path == "/seller/logout":
        return True
    if path.startswith("/admin/security") or path == "/admin/logout":
        return True
    return False


def setup_redirect(request, path: str) -> Optional[str]:
    """A redirect path, 'json' for 403, or 'unauth' for 401 before body checks."""
    import portal

    seller = portal.seller_context(request)
    creator = portal.creator_context(request)
    if path.startswith("/seller/api"):
        if seller is None:
            return "unauth"
        if not seller.get("impersonator") and setup_required("seller", str(seller.get("email") or "")):
            return "json"
        return None
    if path.startswith("/creator/api"):
        if creator is None:
            return "unauth"
        return None
    supplier_path = path.startswith("/seller") or path.startswith("/dashboard") or path.startswith("/pilot/survey")
    if seller and not seller.get("impersonator") and supplier_path:
        if setup_required("seller", str(seller.get("email") or "")):
            if "/api/" in path:
                return "json"
            return "/seller/security"
    if path.startswith("/admin"):
        import auth

        email = auth.session_email(request)
        if email and setup_required("admin", email):
            return "/admin/security"
    return None


def reject_unenrolled_admin(request) -> None:
    """Block an admin session that has not finished authenticator setup. API keys are unchanged."""
    import auth
    from fastapi import HTTPException

    email = auth.session_email(request)
    if email and setup_required("admin", email):
        raise HTTPException(status_code=403, detail="Turn on an authenticator app before using admin tools.")


def begin_enrolment(role: str, email: str, code: str = "", *, restart: bool = False) -> dict:
    """Start setup. A pending key stays until it is confirmed or explicitly restarted."""
    changed = factor_enabled(role, email)
    if changed and not code_ok(role, email, code):
        raise ValueError("Enter the code from your authenticator app")
    if not changed and not restart:
        existing = pending_secret(role, email)
        row = _find(role, email)
        if existing and row is not None:
            return {"secret": existing, "id": row["id"], "changed": False}
    started = start_factor(role, email)
    started["changed"] = changed
    return started


def list_admin_audit() -> list:
    if db.configured():
        from sqlalchemy import select

        from models import AdminAudit

        with db.session_scope() as session:
            rows = session.scalars(select(AdminAudit).order_by(AdminAudit.created_at.desc())).all()
            return [
                {"admin_email": row.admin_email, "action": row.action, "target": row.target, "created_at": row.created_at}
                for row in rows
            ]
    return list(reversed(getattr(db, "memory_admin_audit", [])))


def _find(role: str, email: str) -> Optional[dict]:
    cleaned = (email or "").strip().lower()
    if db.configured():
        from sqlalchemy import select

        from models import SecondFactor

        with db.session_scope() as session:
            row = session.scalar(select(SecondFactor).where(SecondFactor.role == role, SecondFactor.email == cleaned))
            if row is None:
                return None
            return {
                "id": row.id,
                "secret_enc": row.secret_enc,
                "recovery_hashes": list(row.recovery_hashes or []),
                "enabled": row.enabled,
            }
    for row in _factors():
        if row["role"] == role and row["email"] == cleaned:
            return row
    return None


def _upsert(role: str, email: str, secret_enc: str, hashes: list, *, enabled: bool) -> dict:
    cleaned = email.strip().lower()
    if db.configured():
        from sqlalchemy import select

        from models import SecondFactor

        with db.session_scope() as session:
            row = session.scalar(select(SecondFactor).where(SecondFactor.role == role, SecondFactor.email == cleaned))
            if row is None:
                row = SecondFactor(
                    id=str(uuid.uuid4()),
                    role=role,
                    email=cleaned,
                    secret_enc=secret_enc,
                    recovery_hashes=hashes,
                    enabled=enabled,
                    created_at=utcnow(),
                )
                session.add(row)
            else:
                row.secret_enc = secret_enc
                row.recovery_hashes = hashes
                row.enabled = enabled
            session.flush()
            return {"id": row.id, "secret_enc": row.secret_enc, "recovery_hashes": list(hashes), "enabled": enabled}
    found = _find(role, cleaned)
    if found is None:
        found = {"id": str(uuid.uuid4()), "role": role, "email": cleaned, "secret_enc": secret_enc, "recovery_hashes": hashes, "enabled": enabled}
        _factors().append(found)
    else:
        found["secret_enc"] = secret_enc
        found["recovery_hashes"] = hashes
        found["enabled"] = enabled
    return found


def save_team_invite(shop_id: str, email: str) -> None:
    if db.configured():
        from models import TeamInvite

        with db.session_scope() as session:
            session.add(
                TeamInvite(
                    id=str(uuid.uuid4()),
                    shop_id=shop_id,
                    email=email,
                    age_confirmed=True,
                    created_at=utcnow(),
                )
            )
        return
    if not hasattr(db, "memory_team_invites"):
        db.memory_team_invites = []
    db.memory_team_invites.append({"shop_id": shop_id, "email": email, "age_confirmed": True, "created_at": utcnow()})


def log_address_view(sample_id: str, viewer: str) -> None:
    if db.configured():
        from models import AddressView

        with db.session_scope() as session:
            session.add(AddressView(id=str(uuid.uuid4()), sample_id=sample_id, viewer=viewer, viewed_at=utcnow()))
        return
    if not hasattr(db, "memory_address_views"):
        db.memory_address_views = []
    db.memory_address_views.append({"sample_id": sample_id, "viewer": viewer, "viewed_at": utcnow()})


def log_admin_audit(action: str, admin_email: str, target: str) -> None:
    if db.configured():
        from models import AdminAudit

        with db.session_scope() as session:
            session.add(
                AdminAudit(
                    id=str(uuid.uuid4()),
                    admin_email=admin_email,
                    action=action,
                    target=target,
                    created_at=utcnow(),
                )
            )
        return
    if not hasattr(db, "memory_admin_audit"):
        db.memory_admin_audit = []
    db.memory_admin_audit.append({"admin_email": admin_email, "action": action, "target": target, "created_at": utcnow()})


def log_admin_view(admin_email: str, target: str) -> None:
    log_admin_audit("view_as", admin_email, target)


def sydney_time(when) -> str:
    """A readable Australia/Sydney time, for emails and the audit log."""
    from datetime import timezone
    from zoneinfo import ZoneInfo

    if when is None:
        return ""
    if getattr(when, "tzinfo", None) is None:
        when = when.replace(tzinfo=timezone.utc)
    local = when.astimezone(ZoneInfo("Australia/Sydney"))
    hour = local.strftime("%I").lstrip("0") or "12"
    return f"{local.day} {local.strftime('%b %Y')}, {hour}:{local.strftime('%M %p %Z')}"


def store_portal_reset(account, token: str) -> None:
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires = utcnow() + timedelta(minutes=30)
    account.reset_token_hash = digest
    account.reset_expires_at = expires
    _save_account_security(account)


def portal_reset_ok(account, token: str, *, now=None) -> bool:
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    stored = getattr(account, "reset_token_hash", None)
    expires = getattr(account, "reset_expires_at", None)
    if not stored or not expires or not hmac.compare_digest(stored, digest):
        return False
    moment = now or utcnow()
    if getattr(expires, "tzinfo", None) is None and getattr(moment, "tzinfo", None) is not None:
        expires = expires.replace(tzinfo=moment.tzinfo)
    return moment <= expires


def finish_portal_reset(account, password: str) -> None:
    import auth

    account.password_hash = auth.hash_password(password)
    account.reset_token_hash = None
    account.reset_expires_at = None
    account.session_epoch = int(getattr(account, "session_epoch", 0) or 0) + 1
    _save_account_security(account)


def _save_account_security(account) -> None:
    if db.configured():
        from models import PortalAccount

        with db.session_scope() as session:
            row = session.get(PortalAccount, account.id)
            if row is None:
                return
            row.password_hash = account.password_hash
            row.reset_token_hash = getattr(account, "reset_token_hash", None)
            row.reset_expires_at = getattr(account, "reset_expires_at", None)
            row.session_epoch = int(getattr(account, "session_epoch", 0) or 0)
            row.last_user_agent = getattr(account, "last_user_agent", None)
        return
    for row in db.memory_portal_accounts:
        if row.id == account.id:
            row.password_hash = account.password_hash
            row.reset_token_hash = getattr(account, "reset_token_hash", None)
            row.reset_expires_at = getattr(account, "reset_expires_at", None)
            row.session_epoch = int(getattr(account, "session_epoch", 0) or 0)
            row.last_user_agent = getattr(account, "last_user_agent", None)
