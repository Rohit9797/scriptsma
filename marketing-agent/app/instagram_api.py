"""Official Meta / Instagram Graph API client (publishing + comment-to-lead automation)."""

from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any, Dict, List

import requests

from app.config import GENERATED_POSTS_DIR, get_brand_profile, get_settings
from app.database import has_replied_comment, log_activity, record_replied_comment, upsert_lead


def _graph_base() -> str:
    s = get_settings()
    return f"https://graph.facebook.com/{s.graph_api_version}"


def verify_connection() -> Dict[str, Any]:
    """Verify IG_USER_ID and META_ACCESS_TOKEN with Instagram Graph API."""
    s = get_settings()
    if not s.ig_user_id or not s.meta_access_token:
        return {
            "ok": False,
            "error": "Missing IG_USER_ID or META_ACCESS_TOKEN in Settings.",
        }

    url = f"{_graph_base()}/{s.ig_user_id}"
    try:
        resp = requests.get(
            url,
            params={
                "fields": "id,username,name,followers_count,media_count",
                "access_token": s.meta_access_token,
            },
            timeout=10,
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            msg = data.get("error", {}).get("message", resp.text)
            return {"ok": False, "error": msg}
        return {"ok": True, "profile": data}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def resolve_public_image_url(image_filename: str, explicit_url: str = "") -> Dict[str, Any]:
    """Return a public HTTPS URL required by Instagram Graph API media upload."""
    if explicit_url.strip().startswith("https://"):
        return {"ok": True, "url": explicit_url.strip()}

    s = get_settings()
    if s.public_base_url.startswith("https://") and image_filename:
        return {"ok": True, "url": f"{s.public_base_url}/media/{image_filename}"}

    if s.imgbb_api_key and image_filename:
        img_file: Path = GENERATED_POSTS_DIR / image_filename
        if img_file.exists():
            try:
                encoded = base64.b64encode(img_file.read_bytes()).decode("ascii")
                resp = requests.post(
                    "https://api.imgbb.com/1/upload",
                    data={"key": s.imgbb_api_key, "image": encoded},
                    timeout=20,
                )
                payload = resp.json()
                if resp.status_code == 200 and payload.get("success"):
                    return {"ok": True, "url": payload["data"]["url"]}
                return {
                    "ok": False,
                    "error": f"ImgBB upload failed: {payload.get('error', {}).get('message', resp.text)}",
                }
            except Exception as exc:
                return {"ok": False, "error": f"ImgBB upload error: {exc}"}

    return {
        "ok": False,
        "error": (
            "Instagram Graph API requires a public HTTPS image URL. "
            "Add an IMGBB_API_KEY, set a public HTTPS PUBLIC_BASE_URL (e.g. ngrok), "
            "or paste a public HTTPS Image URL on the post."
        ),
    }


def publish_instagram_post(
    caption: str,
    image_filename: str = "",
    explicit_image_url: str = "",
) -> Dict[str, Any]:
    """Create media container and publish it to the connected Instagram Business account."""
    s = get_settings()
    if not s.ig_user_id or not s.meta_access_token:
        return {
            "ok": False,
            "error": "Configure IG_USER_ID and META_ACCESS_TOKEN in Settings first.",
        }

    resolved = resolve_public_image_url(image_filename, explicit_image_url)
    if not resolved["ok"]:
        return resolved

    image_url = resolved["url"]
    base = _graph_base()

    try:
        create_resp = requests.post(
            f"{base}/{s.ig_user_id}/media",
            data={
                "image_url": image_url,
                "caption": caption,
                "access_token": s.meta_access_token,
            },
            timeout=20,
        )
        create_data = create_resp.json()
        if create_resp.status_code >= 400 or "id" not in create_data:
            err = create_data.get("error", {}).get("message", create_resp.text)
            return {"ok": False, "error": f"Container creation failed: {err}"}

        creation_id = create_data["id"]

        for _ in range(5):
            status_resp = requests.get(
                f"{base}/{creation_id}",
                params={"fields": "status_code", "access_token": s.meta_access_token},
                timeout=10,
            )
            status_code = status_resp.json().get("status_code")
            if status_code in (None, "FINISHED"):
                break
            if status_code == "ERROR":
                return {"ok": False, "error": "Instagram rejected media container processing."}
            time.sleep(1.5)

        pub_resp = requests.post(
            f"{base}/{s.ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": s.meta_access_token},
            timeout=20,
        )
        pub_data = pub_resp.json()
        if pub_resp.status_code >= 400 or "id" not in pub_data:
            err = pub_data.get("error", {}).get("message", pub_resp.text)
            return {"ok": False, "error": f"Publish failed: {err}"}

        return {
            "ok": True,
            "ig_media_id": pub_data["id"],
            "public_image_url": image_url,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def fetch_recent_media(limit: int = 6) -> Dict[str, Any]:
    """Fetch recent Instagram posts and engagement metrics."""
    s = get_settings()
    if not s.ig_user_id or not s.meta_access_token:
        return {"ok": False, "items": [], "error": "Instagram API not configured."}
    try:
        resp = requests.get(
            f"{_graph_base()}/{s.ig_user_id}/media",
            params={
                "fields": "id,caption,media_type,permalink,timestamp,like_count,comments_count",
                "limit": limit,
                "access_token": s.meta_access_token,
            },
            timeout=10,
        )
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            return {"ok": False, "items": [], "error": data.get("error", {}).get("message", resp.text)}
        items: List[Dict[str, Any]] = data.get("data", [])
        return {"ok": True, "items": items}
    except Exception as exc:
        return {"ok": False, "items": [], "error": str(exc)}


def sync_comments_and_reply(limit_media: int = 5) -> Dict[str, Any]:
    """Scan recent IG post comments for CTA keywords, reply politely once, and save hot inbound leads."""
    s = get_settings()
    brand = get_brand_profile()
    if not s.ig_user_id or not s.meta_access_token:
        return {"ok": False, "replies_sent": 0, "leads_added": 0, "error": "Instagram API not configured."}

    media_res = fetch_recent_media(limit=limit_media)
    if not media_res["ok"]:
        return {"ok": False, "replies_sent": 0, "leads_added": 0, "error": media_res["error"]}

    base = _graph_base()
    replies_sent = 0
    leads_added = 0
    keywords = s.comment_keywords or ["D2C", "CLINIC", "REALTY", "MVP", "FOOD", "AUTOMATE", "DEMO", "INFO", "PRICE"]

    for media in media_res["items"]:
        media_id = media.get("id")
        if not media_id:
            continue
        try:
            c_resp = requests.get(
                f"{base}/{media_id}/comments",
                params={"fields": "id,text,username,timestamp", "limit": 25, "access_token": s.meta_access_token},
                timeout=10,
            )
            comments = c_resp.json().get("data", [])
        except Exception:
            continue

        for c in comments:
            cid = str(c.get("id") or "")
            text = str(c.get("text") or "").strip()
            username = str(c.get("username") or "").strip()
            if not cid or not text or has_replied_comment(cid):
                continue

            upper_text = text.upper()
            matched_kw = next((kw for kw in keywords if kw in upper_text), None)
            if not matched_kw:
                continue

            reply_msg = (
                f"Thanks @{username}! Check your DM or drop us a quick message at {brand['email']} — "
                f"our {brand['name']} team will share the {matched_kw} details right away."
            )
            try:
                r_resp = requests.post(
                    f"{base}/{cid}/replies",
                    data={"message": reply_msg, "access_token": s.meta_access_token},
                    timeout=10,
                )
                if r_resp.status_code < 400 and "error" not in r_resp.json():
                    record_replied_comment(cid, media_id, username, text)
                    replies_sent += 1
                    new_id = upsert_lead(
                        {
                            "name": f"@{username}" if username else f"IG Commenter {cid[-6:]}",
                            "niche": "startups",
                            "location": brand["location"],
                            "instagram_handle": f"@{username}" if username else "",
                            "source": "IG Comment CTA",
                            "tech_stack": "Inbound IG Lead",
                            "audit_notes": f"Commented '{text[:80]}' (matched {matched_kw})",
                            "opportunity_score": 95,
                            "status": "replied",
                        }
                    )
                    if new_id:
                        leads_added += 1
            except Exception:
                continue

    if replies_sent or leads_added:
        log_activity("instagram", f"Comment sync: {replies_sent} auto-replies sent, {leads_added} hot leads added")

    return {"ok": True, "replies_sent": replies_sent, "leads_added": leads_added}
