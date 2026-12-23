"""Daily marketing agent orchestrator and background APScheduler runner."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler

from app.config import NICHES, get_settings
from app.content_generator import generate_daily_post
from app.database import (
    create_post,
    list_posts,
    log_activity,
    today_local_str,
    update_post,
    upsert_lead,
)
from app.instagram_api import publish_instagram_post, sync_comments_and_reply
from app.lead_finder import discover_leads
from app.outreach import generate_messages_for_lead, get_due_followups

_scheduler: Optional[BackgroundScheduler] = None


def run_daily_agent(
    location: Optional[str] = None,
    niches: Optional[List[str]] = None,
    leads_per_niche: int = 3,
    auto_publish: Optional[bool] = None,
) -> Dict[str, Any]:
    """Execute one full daily cycle: post generation, optional IG publish, comment sync, lead search, follow-up check."""
    settings = get_settings()
    target_location = (location or settings.default_location or "Pune, Maharashtra").strip()
    target_niches = [n for n in (niches or settings.default_niches) if n in NICHES]
    if not target_niches:
        target_niches = list(NICHES.keys())

    today = today_local_str()
    should_publish = settings.auto_publish_ig if auto_publish is None else auto_publish

    # 1. Ensure today's Instagram post exists
    existing_today = [p for p in list_posts(limit=20) if p.get("scheduled_date") == today]
    created_post_id = None
    published_status = "skipped"

    if existing_today:
        today_post = existing_today[0]
        created_post_id = today_post["id"]
    else:
        draft = generate_daily_post(scheduled_date=today)
        created_post_id = create_post(draft)
        today_post = draft
        log_activity("instagram", f"Generated daily post: {draft['title']}")

    if should_publish and today_post.get("status") != "published" and created_post_id:
        full_caption = f"{today_post['caption']}\n\n{today_post['hashtags']}".strip()
        pub_res = publish_instagram_post(
            caption=full_caption,
            image_filename=today_post.get("image_path", ""),
            explicit_image_url=today_post.get("public_image_url", ""),
        )
        if pub_res["ok"]:
            update_post(
                created_post_id,
                {
                    "status": "published",
                    "ig_media_id": pub_res["ig_media_id"],
                    "public_image_url": pub_res.get("public_image_url", ""),
                    "error_message": "",
                },
            )
            published_status = "published"
            log_activity("instagram", f"Auto-published today's post to Instagram (ID: {pub_res['ig_media_id']})")
        else:
            update_post(
                created_post_id,
                {"status": "failed", "error_message": pub_res["error"]},
            )
            published_status = f"failed: {pub_res['error']}"
            log_activity("instagram", "Auto-publish failed", pub_res["error"])

    # 2. Optional comment-to-lead sync
    comment_sync = {"replies_sent": 0, "leads_added": 0}
    if settings.auto_reply_comments and settings.ig_user_id and settings.meta_access_token:
        comment_sync = sync_comments_and_reply()

    # 3. Search lead-worthy businesses across chosen niches
    total_found = 0
    total_added = 0
    for niche_key in target_niches:
        found = discover_leads(
            niche_key=niche_key,
            location=target_location,
            limit=leads_per_niche,
            audit_sites=True,
        )
        total_found += len(found)
        for lead in found:
            msgs = generate_messages_for_lead(lead)
            lead.update(msgs)
            inserted = upsert_lead(lead)
            if inserted:
                total_added += 1

    # 4. Check due follow-ups
    due_followups = get_due_followups()

    summary = {
        "date": today,
        "location": target_location,
        "niches": target_niches,
        "post_id": created_post_id,
        "publish_result": published_status,
        "comment_replies": comment_sync.get("replies_sent", 0),
        "leads_found": total_found,
        "new_leads_added": total_added,
        "due_followups": len(due_followups),
    }
    log_activity(
        "daily_agent",
        f"Daily agent completed for {target_location}: +{total_added} new leads, {len(due_followups)} follow-ups due",
        str(summary),
    )
    return summary


def start_background_scheduler() -> None:
    """Start or reschedule the daily background job inside the dashboard process."""
    global _scheduler
    settings = get_settings()
    if _scheduler is None:
        _scheduler = BackgroundScheduler(daemon=True)
        _scheduler.start()

    _scheduler.add_job(
        run_daily_agent,
        trigger="cron",
        id="scriptedwebs_daily_agent",
        replace_existing=True,
        hour=settings.daily_run_hour,
        minute=settings.daily_run_minute,
    )


def stop_background_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
