"""The 18 or over tick is required. A date of birth is not collected."""

from datetime import date

import pytest
from fastapi import HTTPException

import creatr_age
import db
import pilots
import uat_mode


def test_rule_is_the_tick_and_ignores_a_date_of_birth():
    assert creatr_age.RULE == "All users must be 18 or over."
    missing = creatr_age.check_signup(born=date(1990, 5, 2), attested=False)
    assert missing == "All users must be 18 or over."
    assert creatr_age.check_signup(born=date(2015, 1, 1), attested=True) == ""
    assert creatr_age.check_signup(attested=True) == ""


def test_supplier_application_blocks_an_unticked_age_box():
    with pytest.raises(HTTPException) as caught:
        pilots.apply(
            "seller_pilot",
            name="Sam",
            email="young-seller@example.com",
            role="seller",
            categories="home",
            contact="https://example.com",
            age_confirmed=False,
            touch_state=None,
            consent=False,
            event_id="age",
            paid_service_confirmed=True,
            authority_confirmed=True,
            business_name="Young Co",
        )
    assert caught.value.status_code == 422
    assert caught.value.detail == "All users must be 18 or over."


def test_uat_invite_blocks_when_the_age_box_is_unticked(monkeypatch):
    monkeypatch.setenv("UAT_MODE", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    uat_mode.create_set("partner@example.com")
    token = __import__("auth").issue_form_token("uat-set:seller:partner@example.com")
    with pytest.raises(ValueError) as caught:
        uat_mode.activate_invite(token, born=None, attested=False, password="a-long-password-1")
    assert "All users must be 18 or over" in str(caught.value)
    uat_mode.activate_invite(token, born=None, attested=True, password="a-long-password-1")
    roles = {row.role for row in db.memory_portal_accounts if row.email == "partner@example.com"}
    assert "seller" in roles


def test_logged_out_terms_are_a_placeholder_and_staging_is_not_indexed(monkeypatch):
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)
    page = client.get("/terms/seller")
    assert page.status_code == 200
    assert "Draft — pending legal review" in page.text
    assert "NOT BINDING" not in page.text
    assert "A$29" not in page.text
    monkeypatch.setenv("ENV", "staging")
    staging = client.get("/privacy")
    assert staging.headers.get("x-robots-tag") == "noindex"
    robots = client.get("/robots.txt")
    assert "Disallow: /" in robots.text
    monkeypatch.setenv("ENV", "production")
    assert "x-robots-tag" not in client.get("/privacy").headers
    assert client.get("/robots.txt").status_code == 404


def test_story_frame_does_not_change_the_product():
    import listing_studio

    frame = listing_studio.story_frame({"id": "scene-1"})
    assert frame["width"] == 1080 and frame["height"] == 1920
    assert frame["product_changed"] is False
    assert frame["method"] == "crop_or_extend_background"
