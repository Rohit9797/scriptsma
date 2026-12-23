"""FastAPI web server and REST API for the ScriptedWebs / Client Instagram Marketing Agent."""

from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.agent_runner import (
    run_daily_agent,
    start_background_scheduler,
    stop_background_scheduler,
)
from app import config as app_config
from app.config import (
    BASE_DIR,
    GENERATED_POSTS_DIR,
    INDIA_LOCATIONS,
    NICHES,
    get_brand_profile,
    get_settings,
    save_env_settings,
)
from app.content_generator import generate_daily_post, render_instagram_card
from app.database import (
    create_post,
    delete_lead,
    delete_post,
    get_dashboard_stats,
    get_lead,
    get_post,
    init_db,
    list_leads,
    list_logs,
    list_posts,
    log_activity,
    update_lead,
    update_post,
    upsert_lead,
    utc_now_iso,
)
from app.instagram_api import (
    fetch_recent_media,
    publish_instagram_post,
    sync_comments_and_reply,
    verify_connection,
)
from app.lead_finder import discover_leads
from app.outreach import (
    advance_outreach_status,
    generate_messages_for_lead,
    get_due_followups,
    send_email_outreach,
)

TEMPLATES_DIR = BASE_DIR / "app" / "templates"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    start_background_scheduler()
    yield
    stop_background_scheduler()


app = FastAPI(title="Instagram Marketing & Lead Agent", lifespan=lifespan)
app.mount("/media", StaticFiles(directory=str(GENERATED_POSTS_DIR)), name="media")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


class LeadSearchRequest(BaseModel):
    niche: str = "d2c_brands"
    location: str = "Pune, Maharashtra"
    limit: int = 8
    audit_sites: bool = True


class ManualLeadRequest(BaseModel):
    name: str
    niche: str = "startups"
    location: str = "Pune, Maharashtra"
    website: str = ""
    instagram_handle: str = ""
    email: str = ""
    phone: str = ""
    notes: str = ""


class LeadUpdateRequest(BaseModel):
    name: Optional[str] = None
    niche: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None
    status: Optional[str] = None
    instagram_handle: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    outreach_message: Optional[str] = None
    followup_1_message: Optional[str] = None
    followup_2_message: Optional[str] = None
    notes: Optional[str] = None


class AdvanceStepRequest(BaseModel):
    step: str


class RegenToneRequest(BaseModel):
    tone: Optional[str] = None


class EmailOutreachRequest(BaseModel):
    subject: str = ""
    body: str


class GeneratePostRequest(BaseModel):
    target_niche: str = ""
    custom_topic: str = ""
    scheduled_date: str = ""


class UpdatePostRequest(BaseModel):
    title: Optional[str] = None
    headline: Optional[str] = None
    subheadline: Optional[str] = None
    cta_text: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    public_image_url: Optional[str] = None
    scheduled_date: Optional[str] = None
    status: Optional[str] = None
    regenerate_image: bool = False


class DailyRunRequest(BaseModel):
    location: Optional[str] = None
    niches: Optional[List[str]] = None
    leads_per_niche: int = 2
    auto_publish: Optional[bool] = None


class SettingsUpdateRequest(BaseModel):
    BRAND_NAME: str = "ScriptedWebs"
    BRAND_TAGLINE: str = "Digital Engineering, Web Apps & AI Automation Studio"
    BRAND_LOCATION: str = "Pune, Maharashtra, India"
    BRAND_WEBSITE: str = "https://scriptedwebs.com"
    BRAND_EMAIL: str = "info@scriptedwebs.in"
    BRAND_FOUNDER: str = "Rohit Shinde"
    OUTREACH_TONE: str = "english"
    IG_USER_ID: str = ""
    META_ACCESS_TOKEN: str = ""
    GRAPH_API_VERSION: str = "v21.0"
    IMGBB_API_KEY: str = ""
    PUBLIC_BASE_URL: str = ""
    OPENAI_API_KEY: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: str = "587"
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_NAME: Optional[str] = None
    DAILY_RUN_HOUR: str = "9"
    DAILY_RUN_MINUTE: str = "30"
    AUTO_PUBLISH_IG: str = "false"
    AUTO_REPLY_COMMENTS: str = "false"
    COMMENT_KEYWORDS: str = "D2C,CLINIC,REALTY,MVP,FOOD,AUTOMATE,DEMO,INFO,PRICE"
    DEFAULT_LOCATION: str = "Pune, Maharashtra"
    DEFAULT_NICHES: str = "d2c_brands,clinics,real_estate,startups,restaurants,enterprises"


@app.get("/", response_class=HTMLResponse)
def dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "brand": get_brand_profile(),
            "niches": {k: str(v["label"]) for k, v in NICHES.items()},
            "locations": INDIA_LOCATIONS,
        },
    )


@app.get("/api/overview")
def api_overview() -> Dict[str, Any]:
    s = get_settings()
    return {
        "brand": get_brand_profile(),
        "stats": get_dashboard_stats(),
        "due_followups": get_due_followups(),
        "logs": list_logs(limit=25),
        "ig_configured": bool(s.ig_user_id and s.meta_access_token),
        "image_hosting_ready": bool(s.imgbb_api_key or s.public_base_url.startswith("https://")),
        "smtp_configured": bool(s.smtp_host and s.smtp_user and s.smtp_password),
        "default_location": s.default_location,
        "daily_schedule": f"{s.daily_run_hour:02d}:{s.daily_run_minute:02d}",
        "outreach_tone": s.outreach_tone,
    }


@app.get("/api/leads")
def api_list_leads(niche: str = "", status: str = "", search: str = "") -> Dict[str, Any]:
    return {"leads": list_leads(niche=niche, status=status, search=search)}


@app.get("/api/leads/export.csv")
def api_export_leads_csv():
    rows = list_leads(limit=1000)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "Name",
            "Niche",
            "Location",
            "Website",
            "Instagram",
            "Email",
            "Phone",
            "Tech Stack",
            "Score",
            "Status",
            "Audit Notes",
            "Next Follow-up",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r["id"],
                r["name"],
                r["niche"],
                r["location"],
                r["website"],
                r["instagram_handle"],
                r["email"],
                r["phone"],
                r.get("tech_stack", ""),
                r["opportunity_score"],
                r["status"],
                r["audit_notes"],
                r["next_followup_at"],
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=marketing_leads.csv"},
    )


@app.get("/api/leads/{lead_id}")
def api_get_lead(lead_id: int) -> Dict[str, Any]:
    lead = get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return {"lead": lead}


@app.post("/api/leads/search")
def api_search_leads(payload: LeadSearchRequest) -> Dict[str, Any]:
    found = discover_leads(
        niche_key=payload.niche,
        location=payload.location,
        limit=payload.limit,
        audit_sites=payload.audit_sites,
    )
    added: List[Dict[str, Any]] = []
    for item in found:
        msgs = generate_messages_for_lead(item)
        item.update(msgs)
        new_id = upsert_lead(item)
        if new_id:
            lead_row = get_lead(new_id)
            if lead_row:
                added.append(lead_row)

    log_activity(
        "lead_search",
        f"Searched {NICHES.get(payload.niche, {}).get('label', payload.niche)} in {payload.location}: {len(found)} worthy leads found, {len(added)} new saved",
    )
    return {"found_count": len(found), "added_count": len(added), "added": added}


@app.post("/api/leads")
def api_create_lead(payload: ManualLeadRequest) -> Dict[str, Any]:
    data = payload.model_dump()
    data["source"] = "Manual"
    data["tech_stack"] = "Manual Entry"
    data["audit_notes"] = "Added manually"
    data["opportunity_score"] = 75
    data.update(generate_messages_for_lead(data))
    new_id = upsert_lead(data)
    if not new_id:
        raise HTTPException(status_code=409, detail="Lead already exists for this business/location.")
    return {"lead": get_lead(new_id)}


@app.patch("/api/leads/{lead_id}")
def api_update_lead(lead_id: int, payload: LeadUpdateRequest) -> Dict[str, Any]:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = update_lead(lead_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return {"lead": updated}


@app.post("/api/leads/{lead_id}/advance")
def api_advance_lead(lead_id: int, payload: AdvanceStepRequest) -> Dict[str, Any]:
    if payload.step not in ("initial", "followup_1", "followup_2"):
        raise HTTPException(status_code=400, detail="Invalid outreach step.")
    updated = advance_outreach_status(lead_id, payload.step)
    if not updated:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return {"lead": updated}


@app.post("/api/leads/{lead_id}/regenerate-messages")
def api_regen_lead_messages(lead_id: int, payload: Optional[RegenToneRequest] = None) -> Dict[str, Any]:
    lead = get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    tone = payload.tone if payload else None
    msgs = generate_messages_for_lead(lead, tone=tone)
    updated = update_lead(lead_id, msgs)
    return {"lead": updated}


@app.post("/api/leads/{lead_id}/send-email")
def api_send_lead_email(lead_id: int, payload: EmailOutreachRequest) -> Dict[str, Any]:
    res = send_email_outreach(lead_id, payload.subject, payload.body)
    if not res["ok"]:
        raise HTTPException(status_code=400, detail=res["error"])
    return {"ok": True, "lead": get_lead(lead_id)}


@app.delete("/api/leads/{lead_id}")
def api_delete_lead(lead_id: int) -> Dict[str, Any]:
    if not delete_lead(lead_id):
        raise HTTPException(status_code=404, detail="Lead not found.")
    return {"ok": True}


@app.get("/api/posts")
def api_list_posts() -> Dict[str, Any]:
    return {"posts": list_posts()}


@app.post("/api/posts/generate")
def api_generate_post(payload: GeneratePostRequest) -> Dict[str, Any]:
    draft = generate_daily_post(
        target_niche=payload.target_niche,
        custom_topic=payload.custom_topic,
        scheduled_date=payload.scheduled_date,
    )
    post_id = create_post(draft)
    log_activity("instagram", f"Generated post #{post_id}: {draft['title']}")
    return {"post": get_post(post_id)}


@app.patch("/api/posts/{post_id}")
def api_update_post(post_id: int, payload: UpdatePostRequest) -> Dict[str, Any]:
    existing = get_post(post_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Post not found.")

    updates = {
        k: v
        for k, v in payload.model_dump().items()
        if v is not None and k != "regenerate_image"
    }
    if payload.regenerate_image:
        img_name = render_instagram_card(
            headline=updates.get("headline", existing["headline"]),
            subheadline=updates.get("subheadline", existing["subheadline"]),
            cta_text=updates.get("cta_text", existing["cta_text"]),
            pillar=existing["pillar"],
            target_niche=existing.get("target_niche", "startups"),
        )
        updates["image_path"] = img_name

    updated = update_post(post_id, updates)
    return {"post": updated}


@app.post("/api/posts/{post_id}/publish")
def api_publish_post(post_id: int) -> Dict[str, Any]:
    post = get_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")

    full_caption = f"{post['caption']}\n\n{post['hashtags']}".strip()
    res = publish_instagram_post(
        caption=full_caption,
        image_filename=post.get("image_path", ""),
        explicit_image_url=post.get("public_image_url", ""),
    )
    if not res["ok"]:
        update_post(post_id, {"status": "failed", "error_message": res["error"]})
        log_activity("instagram", f"Publish failed for post #{post_id}", res["error"])
        raise HTTPException(status_code=400, detail=res["error"])

    updated = update_post(
        post_id,
        {
            "status": "published",
            "ig_media_id": res["ig_media_id"],
            "public_image_url": res.get("public_image_url", ""),
            "error_message": "",
            "published_at": utc_now_iso(),
        },
    )
    log_activity("instagram", f"Published post #{post_id} to Instagram (ID: {res['ig_media_id']})")
    return {"ok": True, "post": updated}


@app.delete("/api/posts/{post_id}")
def api_delete_post(post_id: int) -> Dict[str, Any]:
    existing = get_post(post_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Post not found.")
    img_name = (existing.get("image_path") or "").strip()
    if not delete_post(post_id):
        raise HTTPException(status_code=404, detail="Post not found.")
    if img_name:
        still_used = any(p.get("image_path") == img_name for p in list_posts(limit=500))
        if not still_used:
            posts_dir = app_config.GENERATED_POSTS_DIR.resolve()
            img_file = (posts_dir / img_name).resolve()
            if img_file.parent == posts_dir and img_file.exists():
                img_file.unlink(missing_ok=True)
    return {"ok": True}


@app.post("/api/agent/run-daily")
def api_run_daily(payload: DailyRunRequest) -> Dict[str, Any]:
    summary = run_daily_agent(
        location=payload.location,
        niches=payload.niches,
        leads_per_niche=payload.leads_per_niche,
        auto_publish=payload.auto_publish,
    )
    return {"summary": summary}


@app.get("/api/instagram/verify")
def api_ig_verify() -> Dict[str, Any]:
    return verify_connection()


@app.get("/api/instagram/recent")
def api_ig_recent() -> Dict[str, Any]:
    return fetch_recent_media(limit=6)


@app.post("/api/instagram/sync-comments")
def api_ig_sync_comments() -> Dict[str, Any]:
    res = sync_comments_and_reply()
    if not res["ok"]:
        raise HTTPException(status_code=400, detail=res.get("error", "Sync failed"))
    return res


@app.get("/api/settings")
def api_get_settings() -> Dict[str, Any]:
    s = get_settings()
    return {
        "BRAND_NAME": s.brand_name,
        "BRAND_TAGLINE": s.brand_tagline,
        "BRAND_LOCATION": s.brand_location,
        "BRAND_WEBSITE": s.brand_website,
        "BRAND_EMAIL": s.brand_email,
        "BRAND_FOUNDER": s.brand_founder,
        "OUTREACH_TONE": s.outreach_tone,
        "IG_USER_ID": s.ig_user_id,
        "META_ACCESS_TOKEN": ("••••" + s.meta_access_token[-6:]) if len(s.meta_access_token) > 6 else ("set" if s.meta_access_token else ""),
        "META_ACCESS_TOKEN_SET": bool(s.meta_access_token),
        "GRAPH_API_VERSION": s.graph_api_version,
        "IMGBB_API_KEY_SET": bool(s.imgbb_api_key),
        "PUBLIC_BASE_URL": s.public_base_url,
        "OPENAI_API_KEY_SET": bool(s.openai_api_key),
        "SMTP_HOST": s.smtp_host,
        "SMTP_PORT": str(s.smtp_port),
        "SMTP_USER": s.smtp_user,
        "SMTP_PASSWORD_SET": bool(s.smtp_password),
        "SMTP_FROM_NAME": s.smtp_from_name,
        "DAILY_RUN_HOUR": str(s.daily_run_hour),
        "DAILY_RUN_MINUTE": str(s.daily_run_minute),
        "AUTO_PUBLISH_IG": "true" if s.auto_publish_ig else "false",
        "AUTO_REPLY_COMMENTS": "true" if s.auto_reply_comments else "false",
        "COMMENT_KEYWORDS": ",".join(s.comment_keywords),
        "DEFAULT_LOCATION": s.default_location,
        "DEFAULT_NICHES": ",".join(s.default_niches),
    }


@app.post("/api/settings")
def api_save_settings(payload: SettingsUpdateRequest) -> Dict[str, Any]:
    raw = payload.model_dump()
    s = get_settings()
    if not raw["META_ACCESS_TOKEN"] and s.meta_access_token:
        raw["META_ACCESS_TOKEN"] = s.meta_access_token
    if not raw["IMGBB_API_KEY"] and s.imgbb_api_key:
        raw["IMGBB_API_KEY"] = s.imgbb_api_key
    if not raw["OPENAI_API_KEY"] and s.openai_api_key:
        raw["OPENAI_API_KEY"] = s.openai_api_key
    if not raw["SMTP_PASSWORD"] and s.smtp_password:
        raw["SMTP_PASSWORD"] = s.smtp_password
    if not raw.get("SMTP_FROM_NAME"):
        raw["SMTP_FROM_NAME"] = f"{raw['BRAND_FOUNDER']} | {raw['BRAND_NAME']}"
    else:
        raw["SMTP_FROM_NAME"] = str(raw["SMTP_FROM_NAME"])

    save_env_settings(raw)
    start_background_scheduler()
    log_activity("system", "Updated brand, agent & Instagram API settings")
    return {"ok": True}
