"""Journey fixes for v0.30.0."""

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import account_security
import billing_config
import catalogue
import db
import emailer
import portal
import recognition
import services
import stripe_billing
from test_api import INFLUENCER, client
from tests.test_admin import EMAIL, PASSWORD as ADMIN_PASSWORD, _cookie_header, _login, _setup
from tests.test_portal import PASSWORD, _token


def test_sample_tick_is_saved_and_the_closed_page_has_a_menu(monkeypatch):
    import samples as sample_flow

    _setup(monkeypatch)
    shop = client.post("/shops", json={"name": "Sample Shop", "primary_category": "home"}).json()
    admin_cookie = _cookie_header(_login(password=ADMIN_PASSWORD, email=EMAIL))
    admin_page = client.get("/admin", headers=admin_cookie)
    admin_csrf = admin_page.text.split('name="csrf-token" content="', 1)[1].split('"', 1)[0]
    created = client.post(
        f"/admin/api/shops/{shop['id']}/login",
        json={"csrf_token": admin_csrf, "email": "samples@example.com", "password": PASSWORD, "password_confirm": PASSWORD},
        headers=admin_cookie,
    )
    assert created.status_code == 200
    login_page = client.get("/seller")
    signed_in = client.post(
        "/seller/login",
        data={"email": "samples@example.com", "password": PASSWORD, "csrf_token": _token(login_page.text)},
        follow_redirects=False,
    )
    seller_cookie = {"Cookie": signed_in.headers["set-cookie"].split(";", 1)[0]}
    db.memory_shops[shop["id"]].subscription_status = "active"
    db.memory_shops[shop["id"]].shopify_domain = "brand.myshopify.com"
    home = client.get("/seller", headers=seller_cookie)
    assert "Pays on time" not in home.text
    assert "Top seller" not in home.text
    assert "Billing" in home.text
    assert "Request a review" not in home.text
    products = client.get("/seller/products", headers=seller_cookie)
    saved = client.post(
        "/seller/products",
        data={
            "csrf_token": _token(products.text),
            "title": "Closed lamp",
            "category": "home",
            "price": "40",
            "url": "https://brand.example/closed",
            "description": "A lamp",
            "why_chosen": "It is the lamp we want Creatrs to talk about",
            "value_to_creators": "Simple to film in a room and explain in one line",
            "commission": "15",
        },
        headers=seller_cookie,
        follow_redirects=False,
    )
    assert saved.status_code == 303
    closed = next(row for row in db.memory_products.values() if row.title == "Closed lamp")
    assert sample_flow.samples_enabled({"attributes": closed.attributes}) is False
    creator = client.post(
        "/onboard-influencer",
        json={**INFLUENCER, "handle": "@journey"},
        headers=admin_cookie,
    ).json()
    client.post(
        f"/admin/api/creators/{creator['id']}/login",
        json={"csrf_token": admin_csrf, "email": "journey@example.com", "password": "creator-password", "password_confirm": "creator-password"},
        headers=admin_cookie,
    )
    creatr_login = client.get("/creator")
    creatr_in = client.post(
        "/creator/login",
        data={"email": "journey@example.com", "password": "creator-password", "csrf_token": _token(creatr_login.text)},
        follow_redirects=False,
    )
    creatr_cookie = {"Cookie": creatr_in.headers["set-cookie"].split(";", 1)[0]}
    db.memory_shortlists.append(SimpleNamespace(id="sl-journey", product_id=closed.id, shop_id=shop["id"]))
    db.memory_shortlist_items.append(
        SimpleNamespace(id="item-journey", shortlist_id="sl-journey", creator_id=creator["id"], accepted_at=None, declined_at=None)
    )
    request_page = client.get(f"/creator/samples/request?product={closed.id}", headers=creatr_cookie)
    asked = client.post(
        "/creator/samples",
        data={
            "csrf_token": _token(request_page.text),
            "product_id": closed.id,
            "note": "I would show it on a side table",
            "address_line": "1 Test Street",
            "suburb": "Sydney",
            "region": "NSW",
            "postcode": "2000",
        },
        headers=creatr_cookie,
    )
    assert asked.status_code == 422
    assert "This product is not open for samples" in asked.text
    assert "My samples" in asked.text
    assert asked.headers["content-type"].startswith("text/html")
    opened = client.post(
        "/seller/products",
        data={
            "csrf_token": _token(client.get("/seller/products", headers=seller_cookie).text),
            "product_id": closed.id,
            "title": "Closed lamp",
            "category": "home",
            "price": "40",
            "url": "https://brand.example/closed",
            "description": "A lamp",
            "why_chosen": "It is the lamp we want Creatrs to talk about",
            "value_to_creators": "Simple to film in a room and explain in one line",
            "commission": "15",
            "samples_enabled": "yes",
        },
        headers=seller_cookie,
        follow_redirects=False,
    )
    assert opened.status_code == 303
    assert sample_flow.samples_enabled({"attributes": closed.attributes}) is True
    edited = client.get(f"/seller/products?edit={closed.id}", headers=seller_cookie)
    assert 'name="samples_enabled" value="yes" checked' in edited.text


def test_a_new_creatr_is_matchable_and_seed_creators_are_not():
    services.persist_creator(
        {
            "influencer_id": "new-pilot",
            "handle": "@newpilot",
            "active_categories": ["home"],
            "follower_band": "10k-50k",
        }
    )
    services.persist_creator(
        {
            "influencer_id": "old-seed",
            "handle": "@ross_test_creator",
            "active_categories": ["home"],
            "follower_band": "50k-100k",
        }
    )
    loaded = services.load_match_inputs(
        product={"title": "Lamp", "category": "home"},
        product_id=None,
        creators=None,
        all_onboarded=True,
        shop_id=None,
    )
    handles = {row.get("handle") for row in loaded["creators"]}
    assert "@newpilot" in handles
    assert "@ross_test_creator" not in handles


def test_plan_paragraph_follows_the_picked_plan_and_growth_terms():
    end = int(datetime(2027, 1, 20, 1, 0, tzinfo=timezone.utc).timestamp())
    growth = stripe_billing.checkout_disclosure("seller", "growth", "month", offer="PILOTGROWTH", trial_end=end)
    assert "Free until 20 January 2027" in growth
    assert "PILOTGROWTH A$39.50 a month for 3 months" in growth
    assert "then A$79 a month" in growth
    assert "15 March" not in growth
    assert "20 April" not in growth
    starter = stripe_billing.checkout_disclosure("seller", "starter", "month")
    assert "A$29" in starter
    assert "PILOTGROWTH" not in starter
    import portal

    page = portal._billing_body(
        "seller",
        {
            "configured": True,
            "plan_tier": "starter",
            "plans": [
                {"tier": "starter", "label": "Starter", "monthly": "A$29 ex GST", "annual": "A$290 ex GST"},
                {"tier": "growth", "label": "Growth", "monthly": "A$79 ex GST", "annual": "A$790 ex GST"},
            ],
            "disclosures": {
                "plans": [
                    {"tier": "starter", "interval": "month", "label": "Starter", "text": "Starter terms A$29"},
                    {"tier": "starter", "interval": "year", "label": "Starter", "text": "Starter year"},
                    {"tier": "growth", "interval": "month", "label": "Growth", "text": "Growth terms A$79"},
                ],
                "terms": "Seller Terms",
            },
        },
        "tok",
        "/seller/billing",
    )
    assert "class='disclosure'>Starter terms A$29" in page
    assert "A$29 ex GST / month" in page
    assert "ex GST, ex GST" not in page
    assert "ex GST." not in page.split("A$29 ex GST / month", 1)[1][:40]


def test_ladder_and_invite_start_at_contributr():
    assert recognition.tier_key_for(0, pilot_invite=True) == "contributr"
    assert recognition.tier_key_for(5) == "influencr"
    assert recognition.tier_key_for(15) == "trendsettr"
    assert recognition.tier_key_for(40) == "headlinr"
    warned = recognition.apply_quality(40, [{"passed": False}])
    assert warned["key"] == "headlinr"
    assert "one month" in warned["notice"]
    dropped = recognition.apply_quality(40, [{"passed": False}, {"passed": False}])
    assert dropped["key"] == "trendsettr"
    text = Path("emails/invite-creatr.txt").read_text()
    assert "You start at" in text and "Contributr" in text
    assert "skip Contributr" not in text
    assert "Contributr — YOU ARE HERE" in text
    assert "Influencr — 5 confirmed sales" in text
    html = Path("emails/invite-creatr.html").read_text()
    assert "start at Contributr" in html
    assert "skip Contributr" not in html


def test_badges_stay_hidden_until_the_criteria_are_met():
    assert recognition.reliability_badge(0, 0, 0, 0) == ""
    hidden = recognition.top_seller_status(
        confirmed_sales=0,
        distinct_creators=0,
        pay_on_time=0,
        pay_total=0,
        samples_on_time=0,
        sample_total=0,
    )
    assert hidden["earned"] is False
    earned = recognition.top_seller_status(
        confirmed_sales=20,
        distinct_creators=5,
        pay_on_time=3,
        pay_total=3,
        samples_on_time=2,
        sample_total=2,
    )
    assert earned["earned"] is True
    assert recognition.reliability_badge(3, 3, 2, 2) == "Pays on time"


def test_opt_out_waits_for_a_choice_and_can_be_reversed(monkeypatch):
    from fastapi.testclient import TestClient

    import emailer
    import main

    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    url = emailer.invite_opt_out_url("https://example.com", "journey@example.com")
    token = url.rsplit("/", 1)[1]
    app = TestClient(main.app)
    opened = app.get(f"/invite/opt-out/{token}")
    assert opened.status_code == 200
    assert emailer.invite_opted_out("journey@example.com") is False
    assert "Keep me subscribed" in opened.text
    opted = app.post(f"/invite/opt-out/{token}", data={"choice": "out"})
    assert "opted out" in opted.text
    assert emailer.invite_opted_out("journey@example.com") is True
    restored = app.post(f"/invite/opt-out/{token}", data={"choice": "in"})
    assert emailer.invite_opted_out("journey@example.com") is False
    assert "Still subscribed" in restored.text
    assert "Keep me subscribed" not in restored.text
    assert ">Opt out<" in restored.text
    again = app.post(f"/invite/opt-out/{token}", data={"choice": "out"})
    assert "You've opted out" in again.text
    assert "Opt back in" in again.text
    assert ">Opt out<" not in again.text
    assert "Keep me subscribed" not in again.text


def test_sample_request_email_is_branded_and_names_the_product():
    body = emailer.TEMPLATES["sample_requested"]["body"].format(
        handle="@ada", product="Stoneware bowl", url="https://preview.example/seller/samples"
    )
    page = emailer.html_for(
        "sample_requested",
        body,
        {"handle": "@ada", "product": "Stoneware bowl", "url": "https://preview.example/seller/samples", "button": "Open samples", "supplier": True},
    )
    assert "#C2127F" in page
    assert 'name="viewport" content="width=device-width, initial-scale=1.0"' in page
    assert "@ada" in page
    assert "Stoneware bowl" in page
    assert "Open samples" in page
    accepted = emailer.TEMPLATES["sample_accepted"]["body"].format(product="Stoneware bowl", url="https://preview.example/creator/samples")
    accepted_html = emailer.html_for(
        "sample_accepted",
        accepted,
        {"product": "Stoneware bowl", "url": "https://preview.example/creator/samples", "button": "My samples"},
    )
    assert "Stoneware bowl" in accepted_html
    assert "for your sample" not in accepted_html
    assert "My samples" in accepted_html
    filler = {
        "url": "https://preview.example/seller",
        "handle": "@ada",
        "product": "Lamp",
        "ends": "20 January 2027",
        "offer": "",
        "charge_date": "20 January 2027",
        "amount": "A$79",
        "plan": "Growth",
        "unit": "month",
        "code": "PILOTGROWTH",
        "tier": "Growth",
        "when": "today",
        "reset_url": "https://preview.example/seller/forgot",
        "detail": "Your authenticator app changed.",
        "notice": "A note",
        "due": "20 January 2027",
        "period": "2026-12",
        "month": "2026-12",
        "standard": "Post on time.",
        "renews": "20 January 2028",
        "button": "",
    }
    for key, spec in emailer.TEMPLATES.items():
        text = spec["body"].format(**filler)
        html_mail = emailer.html_for(key, text, filler)
        assert html_mail
        assert "#C2127F" in html_mail
        assert 'name="viewport" content="width=device-width, initial-scale=1.0"' in html_mail


def test_pending_authenticator_key_survives_a_reload():
    first = account_security.begin_enrolment("seller", "reload@example.com")
    second = account_security.begin_enrolment("seller", "reload@example.com")
    assert second["secret"] == first["secret"]
    restarted = account_security.begin_enrolment("seller", "reload@example.com", restart=True)
    assert restarted["secret"] != first["secret"]
    assert account_security.pending_secret("seller", "reload@example.com") == restarted["secret"]


def test_key_facts_are_saved_and_samples_column_imports():
    db.memory_shops["facts-shop"] = SimpleNamespace(id="facts-shop", name="Facts")
    product_id = portal.save_product(
        "facts-shop",
        product_id="",
        title="Reading lamp",
        category="home",
        price="40",
        url="https://brand.example/lamp",
        description="",
        commission="15",
        why_chosen="It is the lamp we want Creatrs to talk about",
        value_to_creators="Simple to film on a side table",
        fact_what="A small lamp",
        fact_who="People who read at night",
    )
    stored = db.memory_products[product_id]
    assert stored.attributes["key_facts"] == {"what": "A small lamp", "who": "People who read at night"}
    page = portal._products_page({"id": "facts-shop"}, "tok", {"edit": portal._product_row(stored), "products": []})
    assert 'name="fact_what" value="A small lamp"' in page
    assert 'name="fact_who" value="People who read at night"' in page
    parsed = catalogue.parse_product_csv(
        b"title,url,price,category,image_url,commission,samples\nLamp,https://brand.example/lamp,40,home,,15,yes\n"
    )
    assert parsed[0]["samples_enabled"] is True
    assert "samples" in catalogue.TEMPLATE_CSV.splitlines()[0]


def test_pilot_checkout_charges_nothing_until_20_january(monkeypatch):
    from tests.test_stripe import FakeStripe

    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_placeholder")
    monkeypatch.setenv("OPERATOR_LEGAL_NAME", "Plantr Test Pty Ltd")
    fake = FakeStripe()
    monkeypatch.setattr(stripe_billing, "client", lambda: fake)
    monkeypatch.setattr(stripe_billing, "_portal_email", lambda role, subject_id: "pilot@example.com")
    db.memory_shops["pilot-shop"] = SimpleNamespace(id="pilot-shop", is_pilot=True, signup_campaign="", subscription_status=None)
    end = stripe_billing.pilot_trial_end("seller", "pilot-shop")
    assert end == int(billing_config.pilot_end().timestamp())
    stripe_billing.checkout(
        role="seller",
        subject_id="pilot-shop",
        tier="growth",
        interval="month",
        success_url="https://pay.example/seller/billing",
        cancel_url="https://pay.example/seller/billing",
        trial_end=end,
    )
    created = fake.checkout.sessions.created[0]
    assert created["subscription_data"]["trial_end"] == end
    assert "discounts" not in created
    message = created["custom_text"]["submit"]["message"]
    assert "Free until 20 January 2027" in message
    assert "PILOTGROWTH" in message
    assert "A$39.50" in message
    assert "then A$79" in message
    db.memory_creator_objects["plain-creatr"] = SimpleNamespace(id="plain-creatr", signup_campaign="", founding_number=None)
    assert stripe_billing.pilot_trial_end("creator", "plain-creatr") == end


def test_a_zero_trial_checkout_shows_trial_straight_away():
    creator = SimpleNamespace(
        id="curatr-trial",
        plan_tier="member",
        plan_status="invited",
        subscription_status=None,
        stripe_customer_id=None,
        stripe_subscription_id=None,
        billing_interval=None,
    )
    db.memory_creator_objects[creator.id] = creator
    stripe_billing.apply_event(
        {
            "id": "evt_trial_checkout",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "payment_status": "no_payment_required",
                    "amount_total": 0,
                    "customer": "cus_curatr",
                    "subscription": "sub_curatr",
                    "metadata": {"role": "creator", "subject_id": creator.id, "tier": "curator", "interval": "month"},
                }
            },
        }
    )
    assert creator.plan_tier == "curator"
    assert creator.plan_status == "trial"
    assert creator.subscription_status == "trialing"
    stripe_billing.apply_event(
        {
            "id": "evt_zero_invoice",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "payment_status": "paid",
                    "amount_total": 0,
                    "customer": "cus_curatr",
                    "subscription": "sub_curatr",
                    "metadata": {"role": "creator", "subject_id": creator.id, "tier": "curator", "interval": "month"},
                }
            },
        }
    )
    assert creator.plan_status == "trial"
    stripe_billing.apply_event(
        {
            "id": "evt_zero_paid",
            "type": "invoice.paid",
            "data": {
                "object": {
                    "id": "in_zero",
                    "amount_paid": 0,
                    "currency": "aud",
                    "subscription": "sub_curatr",
                    "customer": "cus_curatr",
                    "metadata": {"role": "creator", "subject_id": creator.id, "tier": "curator", "interval": "month"},
                }
            },
        }
    )
    assert creator.plan_status == "trial"
