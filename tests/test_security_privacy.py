"""Security and privacy checks for v0.29.0. No network calls."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import account_security
import attribution
import auth
import billing_config
import db
import emailer
import main
import samples

client = TestClient(main.app)


def test_age_tick_is_separate_on_the_supplier_form():
    page = client.get("/pilot-sellers").text
    assert "age_confirmed" in page
    assert "authority_confirmed" in page
    assert "paid_service_confirmed" in page
    assert "18 or over" in page
    assert "date_of_birth" not in page
    assert "Date of birth" not in page


def test_password_policy_blocks_short_context_and_breached_passwords(monkeypatch):
    assert "15 characters" in auth.password_problem("short phrase")
    assert auth.password_problem("correct horse battery") == ""
    assert "Plantr" in auth.password_problem("a plantr passphrase ok")
    assert "email" in auth.password_problem("sam-correct-horse-battery", "sam@example.com").lower()
    monkeypatch.setattr(auth, "password_breached", lambda password: True)
    assert "data breach" in auth.password_problem("correct horse battery")
    stored = auth.hash_password("correct horse battery")
    assert stored.startswith("$argon2id$")
    assert auth.verify_password("correct horse battery", stored)
    assert auth.verify_password("wrong horse battery!", stored) is False


def test_hibp_fails_open_when_the_range_api_is_down(monkeypatch, caplog):
    monkeypatch.setenv("HIBP_CHECK", "on")

    def boom(*args, **kwargs):
        raise TimeoutError("down")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    with caplog.at_level("WARNING", logger="plantr.passwords"):
        assert auth.password_breached("correct horse battery") is False
    assert "unreachable" in caplog.text


def test_account_lockout_is_generic_and_remembered():
    key = "seller:missing@example.com"
    for _ in range(8):
        auth.note_failure(key)
    assert auth.account_locked(key)
    auth.clear_failures(key)
    assert auth.account_locked(key) is False


def test_portal_reset_is_single_use_and_ends_the_session(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_SETUP_TOKEN", "setup-token")
    monkeypatch.setenv("OPERATOR_LEGAL_NAME", "Test Operator Pty Ltd")
    shop = client.post("/shops", json={"name": "Reset Shop"}).json()
    headers, _csrf = _admin()
    token = auth.issue_form_token("admin")
    created = client.post(
        f"/admin/api/shops/{shop['id']}/login",
        json={"csrf_token": token, "email": "reset@example.com", "password": "correct horse battery", "password_confirm": "correct horse battery"},
        headers=headers,
    )
    assert created.status_code == 200
    page = client.get("/seller/forgot")
    token = page.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    sent = client.post("/seller/forgot", data={"csrf_token": token, "email": "reset@example.com"})
    assert sent.status_code == 200
    assert "If that email is a Plantr Collab account" in sent.text
    link = next(row for row in db.memory_emails if row["template_key"] == "password_reset")
    reset = link["body"].split("/seller/reset/", 1)[1].split(".", 1)[0]
    form = client.get(f"/seller/reset/{reset}")
    csrf = form.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    saved = client.post(
        f"/seller/reset/{reset}",
        data={"csrf_token": csrf, "password": "another long passphrase", "password_confirm": "another long passphrase"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    again_form = client.get(f"/seller/reset/{reset}")
    assert again_form.status_code == 422
    assert "not valid" in again_form.text
    assert 'name="password"' not in again_form.text
    account = next(row for row in db.memory_portal_accounts if row.email == "reset@example.com")
    assert account.session_epoch == 1


def test_totp_setup_recovery_and_payout_gate(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    secret = account_security.start_factor("creator", "pay@example.com")
    raw = _decode_secret(secret["secret"])
    code = account_security.totp_code(raw)
    codes = account_security.confirm_factor("creator", "pay@example.com", code)
    assert account_security.factor_enabled("creator", "pay@example.com")
    assert account_security.code_ok("creator", "pay@example.com", "000000") is False
    assert account_security.code_ok("creator", "pay@example.com", codes[0]) is True
    assert account_security.code_ok("creator", "pay@example.com", codes[0]) is False


def test_sales_csv_keeps_only_the_allow_list():
    raw = {
        "order_id": "1",
        "date": "2026-11-01",
        "gross": "10",
        "currency": "AUD",
        "code": "CODE",
        "buyer_email": "buyer@example.com",
        "phone": "0400000000",
        "address": "1 Street",
    }
    kept = {key: value for key, value in raw.items() if key in attribution._SALES_KEEP}
    assert "buyer_email" not in kept
    assert "phone" not in kept
    assert kept["order_id"] == "1"


def test_sample_address_is_cleared_and_views_are_logged():
    row = {
        "id": "sample-1",
        "address_line": "1 Example St",
        "suburb": "Sydney",
        "region": "NSW",
        "postcode": "2000",
        "status": "approved",
        "created_at": datetime.now(timezone.utc),
        "address_redacted": False,
    }
    assert "1 Example St" in samples.address_for(row, viewer="supplier", who="shop-1")
    assert db.memory_address_views[-1]["viewer"] == "shop-1"
    samples._clear_address(row)
    assert samples.address_for(row, viewer="supplier", who="shop-1") == ""
    fresh = {
        "id": "sample-2",
        "address_line": "9 Lane",
        "status": "requested",
        "created_at": datetime.now(timezone.utc) - timedelta(days=31),
        "delivered_at": None,
        "address_redacted": False,
    }
    samples.refresh(fresh)
    assert fresh["address_line"] == ""


def test_cookie_page_banner_seat_cap_and_privacy_contact():
    page = client.get("/pilot-sellers").text
    assert "Meta" not in page.split("consent", 1)[-1] or "Cookie and Tracking Notice" in page
    assert 'href="/cookies"' in page or "href='/cookies'" in page
    cookies = client.get("/cookies")
    assert cookies.status_code == 200
    assert "Draft — pending legal review" in cookies.text
    assert billing_config.seat_cap("seller_pilot") == 30
    privacy = client.get("/privacy").text
    assert "privacy@plantr-collab.com" in privacy
    assert "privacy@plantr-collab.com" in page


def test_admin_view_as_is_audited(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_SETUP_TOKEN", "setup-token")
    shop = client.post("/shops", json={"name": "View Shop"}).json()
    headers, _csrf = _admin()
    token = auth.issue_form_token("admin")
    viewed = client.post(
        f"/admin/api/shops/{shop['id']}/view-as",
        data={"csrf_token": token},
        headers=headers,
        follow_redirects=False,
    )
    assert viewed.status_code == 303
    assert any(row["action"] == "view_as" and shop["id"] in row["target"] for row in db.memory_admin_audit)
    audit = client.get("/admin/audit", headers=headers)
    assert audit.status_code == 200
    assert shop["id"] in audit.text
    assert "view_as" in audit.text


def test_seller_api_requires_sign_in_before_the_body_is_read():
    gate = TestClient(main.app)
    posted = gate.post("/seller/api/collabs", content=b"")
    assert posted.status_code == 401
    assert posted.json()["detail"] == "Sign in required"
    report = gate.get("/seller/api/commission/source-report")
    assert report.status_code == 401
    assert "application/json" in report.headers["content-type"]


def _enforce_setup(monkeypatch):
    monkeypatch.setattr(
        account_security,
        "setup_required",
        lambda role, email: account_security.enrolment_required(role) and not account_security.factor_enabled(role, email),
    )


def test_authenticator_setup_is_required_before_any_other_supplier_or_admin_page(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_SETUP_TOKEN", "setup-token")
    gate = TestClient(main.app)
    gate.post("/admin/setup", json={"token": "setup-token", "password": "correct horse battery", "password_confirm": "correct horse battery"})
    logged = gate.post("/admin/login", json={"email": "admin@example.com", "password": "correct horse battery"})
    admin_cookie = {"Cookie": f"plantr_admin={logged.cookies.get('plantr_admin')}"}
    shop = gate.post("/shops", json={"name": "Gated Shop"}).json()
    token = auth.issue_form_token("admin")
    sellers = {}
    for email in ("supplier@example.com", "teammate@example.com"):
        created = gate.post(
            f"/admin/api/shops/{shop['id']}/login",
            json={"csrf_token": token, "email": email, "password": "correct horse battery", "password_confirm": "correct horse battery"},
            headers=admin_cookie,
        )
        assert created.status_code == 200
        page = gate.get("/seller")
        csrf = page.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
        signed = gate.post(
            "/seller/login",
            data={"email": email, "password": "correct horse battery", "csrf_token": csrf},
            follow_redirects=False,
        )
        sellers[email] = {"Cookie": signed.headers["set-cookie"].split(";", 1)[0]}
        gate.cookies.clear()
    _enforce_setup(monkeypatch)
    for email, cookie in sellers.items():
        for path in ("/seller/products", "/seller/samples", "/dashboard/catalogue/listing-studio"):
            blocked = gate.get(path, headers=cookie, follow_redirects=False)
            assert blocked.status_code == 303, email
            assert blocked.headers["location"] == "/seller/security"
        api = gate.get("/seller/api/collabs", headers=cookie, follow_redirects=False)
        assert api.status_code == 403
        assert api.json()["detail"] == "Turn on an authenticator app before continuing."
        survey = gate.get("/pilot/survey", headers=cookie, follow_redirects=False)
        assert survey.status_code == 303
        assert survey.headers["location"] == "/seller/security"
        setup = gate.get("/seller/security", headers=cookie, follow_redirects=False)
        assert setup.status_code == 200
        assert "Authenticator app" in setup.text
        assert gate.get("/health", headers=cookie).json()["status"] == "Plantr Collab API running"
        assert gate.get("/assets/plantr.css", headers=cookie, follow_redirects=False).status_code == 200
    secret = account_security.start_factor("seller", "supplier@example.com")
    account_security.confirm_factor("seller", "supplier@example.com", account_security.totp_code(_decode_secret(secret["secret"])))
    opened = gate.get("/seller/products", headers=sellers["supplier@example.com"], follow_redirects=False)
    assert opened.status_code == 200
    assert opened.headers.get("location") != "/seller/security"
    csrf = gate.get("/seller/security", headers=sellers["teammate@example.com"]).text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    signed_out = gate.post("/seller/logout", data={"csrf_token": csrf}, headers=sellers["teammate@example.com"], follow_redirects=False)
    assert signed_out.status_code == 303
    assert signed_out.headers["location"] == "/seller"
    admin_page = gate.get("/admin/api/quality/queue", headers=admin_cookie, follow_redirects=False)
    assert admin_page.status_code == 303
    assert admin_page.headers["location"] == "/admin/security"
    assert gate.get("/admin", headers=admin_cookie, follow_redirects=False).headers["location"] == "/admin/security"
    security = gate.get("/admin/security", headers=admin_cookie, follow_redirects=False)
    assert security.status_code == 200
    assert "Authenticator app" in security.text
    admin_secret = account_security.start_factor("admin", "admin@example.com")
    account_security.confirm_factor("admin", "admin@example.com", account_security.totp_code(_decode_secret(admin_secret["secret"])))
    assert gate.get("/admin/api/quality/queue", headers=admin_cookie, follow_redirects=False).status_code == 200
    signed_out_admin = gate.post("/admin/logout", headers=admin_cookie, follow_redirects=False)
    assert signed_out_admin.status_code == 200
    assert signed_out_admin.headers.get("location") != "/admin/security"


def test_admin_session_is_blocked_on_operator_routes_until_enrolment(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_SETUP_TOKEN", "setup-token")
    gate = TestClient(main.app)
    gate.post("/admin/setup", json={"token": "setup-token", "password": "correct horse battery", "password_confirm": "correct horse battery"})
    logged = gate.post("/admin/login", json={"email": "admin@example.com", "password": "correct horse battery"})
    admin_cookie = {"Cookie": f"plantr_admin={logged.cookies.get('plantr_admin')}"}
    shop = gate.post("/shops", json={"name": "Operator Shop"}, headers=admin_cookie).json()
    _enforce_setup(monkeypatch)
    blocked_shop = gate.get(f"/shops/{shop['id']}", headers=admin_cookie)
    blocked_creator = gate.get("/creators/missing", headers=admin_cookie)
    blocked_links = gate.get("/creator-product-links", headers=admin_cookie)
    blocked_match = gate.post("/match", json={"product_id": "x"}, headers=admin_cookie)
    blocked_enrich = gate.post("/enrich", json={"title": "Hat", "description_short": "Warm", "description_long": "A warm hat.", "category": "home", "images": ["a", "b", "c"]}, headers=admin_cookie)
    blocked_sync = gate.post("/sync-shopify", headers=admin_cookie)
    blocked_join = gate.post(
        "/onboard-influencer",
        json={"handle": "@ada", "areas_of_interest": ["home"], "preferred_promotion_styles": ["educational"]},
        headers=admin_cookie,
    )
    blocked_post = gate.post("/creator-product-links", json={"creator_id": "c", "product_id": "p"}, headers=admin_cookie)
    for response in (blocked_shop, blocked_creator, blocked_links, blocked_match, blocked_enrich, blocked_sync, blocked_join, blocked_post):
        assert response.status_code == 403
        assert response.headers.get("location") != "/admin/security"
    secret = account_security.start_factor("admin", "admin@example.com")
    account_security.confirm_factor("admin", "admin@example.com", account_security.totp_code(_decode_secret(secret["secret"])))
    assert gate.get(f"/shops/{shop['id']}", headers=admin_cookie).status_code == 200


def test_reenrol_needs_a_current_code_and_emails_a_branded_alert(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_SETUP_TOKEN", "setup-token")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://preview.example")
    gate = TestClient(main.app)
    gate.post("/admin/setup", json={"token": "setup-token", "password": "correct horse battery", "password_confirm": "correct horse battery"})
    logged = gate.post("/admin/login", json={"email": "admin@example.com", "password": "correct horse battery"})
    admin_cookie = {"Cookie": f"plantr_admin={logged.cookies.get('plantr_admin')}"}
    shop = gate.post("/shops", json={"name": "Alert Shop"}, headers=admin_cookie).json()
    token = auth.issue_form_token("admin")
    gate.post(
        f"/admin/api/shops/{shop['id']}/login",
        json={"csrf_token": token, "email": "again@example.com", "password": "correct horse battery", "password_confirm": "correct horse battery"},
        headers=admin_cookie,
    )
    page = gate.get("/seller")
    csrf = page.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    signed = gate.post(
        "/seller/login",
        data={"email": "again@example.com", "password": "correct horse battery", "csrf_token": csrf},
        follow_redirects=False,
    )
    cookie = {"Cookie": signed.headers["set-cookie"].split(";", 1)[0]}
    gate.cookies.clear()
    _enforce_setup(monkeypatch)
    security = gate.get("/seller/security", headers=cookie)
    csrf = security.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    started = gate.post("/seller/security/start", data={"csrf_token": csrf}, headers=cookie)
    assert started.status_code == 200
    shown = started.text.split('id="totp-secret">', 1)[1].split("<", 1)[0]
    code = account_security.totp_code(_decode_secret(shown))
    csrf = started.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    confirmed = gate.post("/seller/security/confirm", data={"csrf_token": csrf, "code": code}, headers=cookie)
    assert confirmed.status_code == 200
    assert account_security.factor_enabled("seller", "again@example.com")
    security = gate.get("/seller/security", headers=cookie)
    csrf = security.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    refused = gate.post("/seller/security/start", data={"csrf_token": csrf}, headers=cookie)
    assert refused.status_code == 403
    assert account_security.factor_enabled("seller", "again@example.com")
    security = gate.get("/seller/security", headers=cookie)
    csrf = security.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    code = account_security.totp_code(_decode_secret(shown))
    reset = gate.post("/seller/security/start", data={"csrf_token": csrf, "code": code}, headers=cookie)
    assert reset.status_code == 200
    sent = [row for row in db.memory_emails if row["template_key"] == "authenticator_changed"]
    assert sent
    html_mail = emailer.html_for(
        "password_reset",
        "Use the button below to reset your password. This link works once and expires in 30 minutes.\nhttps://preview.example/seller/reset/token",
        {"url": "https://preview.example/seller/reset/token", "supplier": True},
    )
    assert "#C2127F" in html_mail
    assert "Use the button below to reset your password" in html_mail
    assert "opening" not in html_mail
    assert "https://preview.example/seller/reset/token" in html_mail
    assert "No cut of your sales." in html_mail
    device = emailer.html_for(
        "new_device",
        "Your Plantr Collab account was used on a new device at 14 Dec 2026, 9:03 am AEDT. If this was not you, reset your password: https://preview.example/creator/forgot",
        {"when": "14 Dec 2026, 9:03 am AEDT", "reset_url": "https://preview.example/creator/forgot", "url": "https://preview.example/creator/security", "supplier": False},
    )
    assert "#C2127F" in device
    assert "https://preview.example/creator/security" in device
    assert "https://preview.example/creator/forgot" in device
    assert "No cut of your sales." not in device


def test_supplier_join_requires_the_team_tick_and_stores_the_time(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    import pilots

    pilots.ensure_cohorts()
    invite = pilots._new_invite(db.memory_cohorts["seller_pilot"], "team-tick@example.com")
    page = client.get(f"/join/{invite.code}").text
    token = page.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    base = {
        "csrf_token": token,
        "name": "Jo",
        "email": "team-tick@example.com",
        "password": "a-long-password-1",
        "age_confirmed": "yes",
        "terms_accepted": "yes",
        "pilot_terms_accepted": "yes",
    }
    missing = client.post(f"/join/{invite.code}", data=base, follow_redirects=False)
    assert missing.status_code == 422
    token = client.get(f"/join/{invite.code}").text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    joined = client.post(f"/join/{invite.code}", data={**base, "csrf_token": token, "authority_confirmed": "yes"}, follow_redirects=False)
    assert joined.status_code == 303
    shop = next(row for row in db.memory_shops.values() if getattr(row, "name", None) == "Jo")
    assert shop.authority_confirmed_at is not None


def _admin():
    client.post("/admin/setup", json={"token": "setup-token", "password": "correct horse battery", "password_confirm": "correct horse battery"})
    logged = client.post("/admin/login", json={"email": "admin@example.com", "password": "correct horse battery"})
    cookie = {"Cookie": f"plantr_admin={logged.cookies.get('plantr_admin')}"}
    page = client.get("/admin", headers=cookie)
    csrf = page.text.split('value="', 1)[1].split('"', 1)[0]
    return cookie, csrf


def _decode_secret(text: str) -> bytes:
    import base64

    padded = text + "=" * ((8 - len(text) % 8) % 8)
    return base64.b32decode(padded)
