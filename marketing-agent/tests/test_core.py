"""Unit and API tests for ScriptedWebs / Client Instagram Marketing Agent."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from app import config, database
from app.content_generator import generate_daily_post
from app.instagram_api import publish_instagram_post, sync_comments_and_reply, verify_connection
from app.lead_finder import _detect_tech_stack, _parse_json_ld, is_worthy_business_candidate
from app.outreach import advance_outreach_status, generate_messages_for_lead
from app.web import app


def _setup_temp_db(tmp_path: Path, monkeypatch) -> Path:
    db_file = tmp_path / "test_agent.db"
    posts_dir = tmp_path / "posts"
    posts_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(database, "DB_PATH", db_file)
    monkeypatch.setattr(config, "GENERATED_POSTS_DIR", posts_dir)
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
    import app.content_generator as cg
    import app.instagram_api as ig

    monkeypatch.setattr(cg, "GENERATED_POSTS_DIR", posts_dir)
    monkeypatch.setattr(ig, "GENERATED_POSTS_DIR", posts_dir)
    database.init_db(db_file)
    return db_file


def test_worthiness_filter_and_tech_stack() -> None:
    assert is_worthy_business_candidate("Top 10 Dental Clinics in Pune", "https://exampleblog.com/top-10") is False
    assert is_worthy_business_candidate("Hospitals", "https://example.com") is False
    assert is_worthy_business_candidate("Practo Clinic", "https://www.practo.com/pune/clinic") is False
    assert is_worthy_business_candidate("Kaya Skin & Dental Clinic", "https://kayaclinicpune.in") is True

    stack = _detect_tech_stack("<html><script src='https://cdn.shopify.com/app.js'></script><a href='https://wa.me/919800000000'>WA</a></html>")
    assert "Shopify" in stack
    assert "WhatsApp Widget" in stack

    soup = BeautifulSoup(
        '<script type="application/ld+json">{"@type":"LocalBusiness","email":"hello@brand.in","telephone":"+919876543210","sameAs":["https://instagram.com/brand_in"]}</script>',
        "html.parser",
    )
    ld = _parse_json_ld(soup)
    assert ld["email"] == "hello@brand.in"
    assert ld["instagram"] == "@brand_in"


def test_lead_lifecycle_and_outreach_tones(tmp_path: Path, monkeypatch) -> None:
    db_file = _setup_temp_db(tmp_path, monkeypatch)
    lead_data = {
        "name": "Apex Dental Care",
        "niche": "clinics",
        "location": "Kothrud, Pune",
        "website": "https://apexdental.in",
        "tech_stack": "WordPress",
        "instagram_handle": "@apexdentalpune",
        "audit_notes": "No visible chat/WhatsApp/booking automation",
        "opportunity_score": 88,
    }
    en_msgs = generate_messages_for_lead(lead_data, tone="english")
    mr_msgs = generate_messages_for_lead(lead_data, tone="marathi")
    hi_msgs = generate_messages_for_lead(lead_data, tone="hinglish")
    assert "ScriptedWebs" in en_msgs["outreach_message"]
    assert "Namaskar" in mr_msgs["outreach_message"]
    assert "aapke" in hi_msgs["outreach_message"]

    lead_data.update(en_msgs)
    lead_id = database.upsert_lead(lead_data, db_path=db_file)
    assert lead_id is not None
    assert database.upsert_lead(lead_data, db_path=db_file) is None

    updated = advance_outreach_status(lead_id, "initial")
    assert updated is not None
    assert updated["status"] == "outreach_sent"
    assert updated["next_followup_at"] != ""


def test_post_generation_with_custom_brand(tmp_path: Path, monkeypatch) -> None:
    _setup_temp_db(tmp_path, monkeypatch)
    monkeypatch.setenv("BRAND_NAME", "Acme Studio")
    draft = generate_daily_post(target_niche="d2c_brands", scheduled_date="2026-12-18")
    img_path = config.GENERATED_POSTS_DIR / draft["image_path"]
    assert img_path.exists()
    assert img_path.stat().st_size > 1000
    assert "Acme Studio" in draft["caption"]


def test_instagram_publish_and_comment_sync_mocked(tmp_path: Path, monkeypatch) -> None:
    _setup_temp_db(tmp_path, monkeypatch)
    monkeypatch.setenv("IG_USER_ID", "17841400000000000")
    monkeypatch.setenv("META_ACCESS_TOKEN", "test_token_123")

    mock_get = MagicMock(status_code=200)
    mock_get.json.return_value = {"id": "17841400000000000", "username": "scriptedwebs", "followers_count": 500}
    with patch("app.instagram_api.requests.get", return_value=mock_get):
        res = verify_connection()
        assert res["ok"] is True

    mock_post_create = MagicMock(status_code=200)
    mock_post_create.json.return_value = {"id": "container_1"}
    mock_status = MagicMock(status_code=200)
    mock_status.json.return_value = {"status_code": "FINISHED"}
    mock_post_pub = MagicMock(status_code=200)
    mock_post_pub.json.return_value = {"id": "ig_media_999"}

    with patch("app.instagram_api.requests.post", side_effect=[mock_post_create, mock_post_pub]), patch(
        "app.instagram_api.requests.get", return_value=mock_status
    ):
        pub = publish_instagram_post(
            caption="Test caption",
            explicit_image_url="https://example.com/post.png",
        )
        assert pub["ok"] is True
        assert pub["ig_media_id"] == "ig_media_999"

    # Comment-to-lead sync check (and no double reply)
    mock_media = MagicMock(status_code=200)
    mock_media.json.return_value = {"data": [{"id": "media_1"}]}
    mock_comments = MagicMock(status_code=200)
    mock_comments.json.return_value = {
        "data": [{"id": "cmt_1", "text": "D2C details please!", "username": "founder_pune"}]
    }
    mock_reply = MagicMock(status_code=200)
    mock_reply.json.return_value = {"id": "rep_1"}

    with patch("app.instagram_api.requests.get", side_effect=[mock_media, mock_comments, mock_media, mock_comments]), patch(
        "app.instagram_api.requests.post", return_value=mock_reply
    ):
        sync1 = sync_comments_and_reply()
        assert sync1["replies_sent"] == 1
        assert sync1["leads_added"] == 1
        sync2 = sync_comments_and_reply()
        assert sync2["replies_sent"] == 0


def test_fastapi_dashboard_and_apis(tmp_path: Path, monkeypatch) -> None:
    _setup_temp_db(tmp_path, monkeypatch)

    with TestClient(app) as client:
        r_home = client.get("/")
        assert r_home.status_code == 200

        r_lead = client.post(
            "/api/leads",
            json={
                "name": "Spice Route Bistro",
                "niche": "restaurants",
                "location": "Indiranagar, Bengaluru",
                "instagram_handle": "@spicerouteblr",
            },
        )
        assert r_lead.status_code == 200
        lead_id = r_lead.json()["lead"]["id"]

        r_single = client.get(f"/api/leads/{lead_id}")
        assert r_single.status_code == 200
        assert r_single.json()["lead"]["name"] == "Spice Route Bistro"

        r_regen = client.post(
            f"/api/leads/{lead_id}/regenerate-messages",
            json={"tone": "marathi"},
        )
        assert r_regen.status_code == 200
        assert "Namaskar" in r_regen.json()["lead"]["outreach_message"]

        r_post = client.post(
            "/api/posts/generate",
            json={"target_niche": "restaurants", "custom_topic": "Direct Table Bookings"},
        )
        assert r_post.status_code == 200
        post_obj = r_post.json()["post"]
        img_file = config.GENERATED_POSTS_DIR / post_obj["image_path"]
        assert img_file.exists()

        r_del_post = client.delete(f"/api/posts/{post_obj['id']}")
        assert r_del_post.status_code == 200
        assert not img_file.exists()

        r_set = client.post(
            "/api/settings",
            json={
                "BRAND_NAME": "Nova Dental",
                "BRAND_FOUNDER": "Dr. Mehta",
                "BRAND_EMAIL": "hello@novadental.in",
            },
        )
        assert r_set.status_code == 200
        r_get_set = client.get("/api/settings")
        assert r_get_set.json()["SMTP_FROM_NAME"] == "Dr. Mehta | Nova Dental"

        r_csv = client.get("/api/leads/export.csv")
        assert r_csv.status_code == 200
        assert "Spice Route Bistro" in r_csv.text

        r_ov = client.get("/api/overview")
        assert r_ov.status_code == 200
        assert r_ov.json()["stats"]["total_leads"] == 1
