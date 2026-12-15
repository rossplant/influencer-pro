"""TikTok Shop repositioning: paid-via, FAQ flag, sold via, survey, and Influencr order."""

from fastapi.testclient import TestClient

import commission
import main
import recognition
import samples
import site_copy
from tests.test_admin import EMAIL, PASSWORD, _cookie_header, _login, _setup

client = TestClient(main.app)
HTML = {"Accept": "text/html"}


def test_tiktok_shop_is_not_offered_to_suppliers(monkeypatch):
    _setup(monkeypatch)
    monkeypatch.setenv("UAT_MODE", "1")
    logged = _login()
    assert logged.status_code == 200
    page = client.get("/pilot-sellers")
    assert "You set the commission and pay it only on confirmed sales, settled directly." in page.text
    assert "TikTok Shop and Shopify Collabs settlement" not in page.text
    assert "Find, agree and manage every collab in one place. No cut of your sales." in page.text
    assert "Find, agree and track every collab" not in page.text
    try:
        commission.create_offer(
            "shop",
            actor="seller",
            ip=None,
            creator_id="c",
            product_id=None,
            shortlist_item_id=None,
            commission_rate=10,
            payment_terms_days=None,
            paid_via="tiktok_shop",
        )
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 422
        assert "not open in Australia" in str(exc.detail)
    else:
        raise AssertionError("tiktok_shop should be refused")
    assert "tiktok_shop" in commission.PAID_VIA


def test_supplier_collab_form_hides_tiktok_shop(monkeypatch):
    from tests.test_seller_catalogue import _seller

    _shop, seller_cookie = _seller(monkeypatch)
    find = client.get("/seller/find", headers={**seller_cookie, **HTML})
    assert find.status_code == 200
    assert 'value="tiktok_shop"' not in find.text
    assert 'value="shopify_collabs"' in find.text
    assert "TikTok Shop is not open in Australia yet." in find.text


def test_shop_faq_is_draft_and_staging_only(monkeypatch):
    monkeypatch.delenv("FAQ_SHOP_ENTRY", raising=False)
    monkeypatch.setenv("ENV", "staging")
    assert "Why pay for matching" not in client.get("/pilot-sellers").text
    monkeypatch.setenv("FAQ_SHOP_ENTRY", "1")
    page = client.get("/pilot-sellers")
    assert "DRAFT" in page.text
    assert "Why pay for matching when TikTok Shop has its own affiliate programs?" in page.text
    assert "no cut of your sales" in page.text.lower()
    monkeypatch.setenv("ENV", "production")
    hidden = client.get("/pilot-sellers")
    assert "Why pay for matching when TikTok Shop" not in hidden.text


def test_sold_via_is_saved_on_the_product_edit_page(monkeypatch):
    from tests.test_seller_catalogue import _seller

    shop, cookie = _seller(monkeypatch)
    page = client.get("/seller/products", headers={**cookie, **HTML})
    assert "Sold via" in page.text
    assert "tiktok" not in page.text.lower()
    assert "YouTube" not in page.text
    token = page.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    saved = client.post(
        "/seller/products",
        data={
            "csrf_token": token,
            "title": "Oak board",
            "category": "home",
            "price": "64",
            "url": "https://example.com/board",
            "why_chosen": "A board for the table.",
            "value_to_creators": "Easy to show in a story.",
            "commission": "12",
            "sold_via": ["own_site", "amazon_com_au"],
        },
        headers=cookie,
        follow_redirects=False,
    )
    assert saved.status_code == 303
    again = client.get("/seller/products", headers={**cookie, **HTML})
    assert "Sold via: Own site, Amazon.com.au" in again.text
    assert shop["id"]


def test_pilot_survey_answers_are_in_the_admin_csv(monkeypatch):
    _setup(monkeypatch)
    import auth

    admin = _cookie_header(_login())
    shop = client.post("/shops", json={"name": "Survey Shop"}, headers=admin).json()
    token = auth.issue_form_token("admin")
    created = client.post(
        f"/admin/api/shops/{shop['id']}/login",
        json={"csrf_token": token, "email": "survey@example.com", "password": "correct horse battery", "password_confirm": "correct horse battery"},
        headers=admin,
    )
    assert created.status_code == 200
    page = client.get("/seller")
    csrf = page.text.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    signed = client.post(
        "/seller/login",
        data={"email": "survey@example.com", "password": "correct horse battery", "csrf_token": csrf},
        follow_redirects=False,
    )
    cookie = {"Cookie": signed.headers["set-cookie"].split(";", 1)[0]}
    logged_out = client.post("/pilot/survey", data={"tiktok_shop_2027": "yes", "pay_for_matches": "yes", "stay_paid": "yes"})
    assert logged_out.status_code == 401
    saved = client.post(
        "/pilot/survey",
        data={"tiktok_shop_2027": "unsure", "pay_for_matches": "yes", "stay_paid": "no"},
        headers=cookie,
    )
    assert saved.status_code == 200
    assert "Saved" in saved.text
    csv_page = client.get("/admin/pilots/surveys.csv", headers=_cookie_header(_login()))
    assert csv_page.status_code == 200
    assert "tiktok_shop_2027,pay_for_matches,stay_paid" in csv_page.text
    assert "unsure,yes,no" in csv_page.text


def test_influencr_sorts_above_contributr_after_score():
    matches = [
        {"score": 10, "creator": {"tier_key": "contributr", "handle": "@low"}},
        {"score": 10, "creator": {"tier_key": "influencr", "handle": "@mid"}},
        {"score": 20, "creator": {"tier_key": "contributr", "handle": "@best"}},
    ]
    ordered = recognition.prefer_influencr(matches)
    assert [row["creator"]["handle"] for row in ordered] == ["@best", "@mid", "@low"]
    rows = samples.order_for_supplier(
        [
            {"creator_id": "c1", "tier_key": "contributr", "created_at": "2026-01-02", "shop_id": "s"},
            {"creator_id": "c2", "tier_key": "influencr", "created_at": "2026-01-03", "shop_id": "s"},
        ]
    )
    assert rows[0]["tier_key"] == "influencr"


def test_support_lines_keep_the_approved_headlines():
    sellers = site_copy.landing_html("seller")
    creatrs = site_copy.landing_html("creator")
    assert "Hand-picked Creatrs. Your store, your customer. No cut of your sales." in sellers
    assert "Carefully selected, then matched." in sellers
    assert "Your store, your customer. Creatrs share a link or code that sends buyers to your own site, from any app." in sellers
    assert "Find products you genuinely rate." in creatrs
    assert "Cultivate their story, your way." in creatrs
    assert "Hand-picked suppliers, a sample, a due date and a clear #Ad label." in creatrs
    blob = (sellers + creatrs).lower()
    assert "creators" not in blob
    assert "influencer" not in blob
    assert "underserved" not in blob
