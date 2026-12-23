"""Personalized outreach and follow-up sequence engine with English/Hinglish/Marathi tones."""

from __future__ import annotations

import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict, List, Optional

from app.config import NICHES, get_brand_profile, get_settings
from app.database import get_lead, list_leads, log_activity, today_local_str, update_lead


def _build_specific_hook(lead: Dict[str, Any], tone: str) -> str:
    name = (lead.get("name") or "your business").strip()
    website = (lead.get("website") or "").strip()
    audit = (lead.get("audit_notes") or "").strip()
    tech = (lead.get("tech_stack") or "").strip()
    location = (lead.get("location") or "India").strip()

    if not website or "No Website" in tech:
        if tone == "marathi":
            return f"{name} sathi ajun dedicated website kinva automated booking/inquiry flow disat nahiye."
        if tone == "hinglish":
            return f"{name} ke liye abhi dedicated website ya automated inquiry flow listed nahi dikha."
        return f"I noticed {name} doesn't have a dedicated website or automated inquiry flow listed yet."

    if "Shopify" in tech or "WooCommerce" in tech:
        stack_name = "Shopify" if "Shopify" in tech else "WooCommerce"
        if tone == "marathi":
            return f"Tumchi {stack_name} site ({website}) pahili—checkout speed ani automated WhatsApp order follow-ups mule conversion ajun vadhu shakte."
        if tone == "hinglish":
            return f"Aapki {stack_name} site ({website}) dekhi—checkout speed aur WhatsApp/CRM automation add karke conversions kaafi badh sakte hain."
        return f"I checked {name}'s {stack_name} store ({website}) and spotted quick wins around checkout speed & automated WhatsApp/CRM retention."

    if "No HTTPS" in audit or "Missing mobile viewport" in audit or "No visible chat/WhatsApp/booking automation" in audit:
        if tone == "marathi":
            return f"{name} chi website ({website}) check keli—mobile experience ani 24/7 WhatsApp/booking automation add kelyas inquiries double hou shaktat."
        if tone == "hinglish":
            return f"{name} ki website ({website}) dekhi—mobile UX aur 24/7 WhatsApp/booking automation add karne se direct inquiries boost ho sakti hain."
        return f"I reviewed {name}'s website ({website}) and noticed an easy opportunity to add mobile UX polish + 24/7 WhatsApp/booking automation."

    if tone == "marathi":
        return f"{location} madhil {name} che kaam khup chhan ahe!"
    if tone == "hinglish":
        return f"{location} mein {name} ka kaam kaafi impressive laga!"
    return f"Really liked what {name} is building in {location}!"


def generate_messages_for_lead(
    lead: Dict[str, Any],
    tone: Optional[str] = None,
) -> Dict[str, str]:
    """Generate personalized initial DM, Day-3 Follow-Up 1, and Day-7 Follow-Up 2."""
    settings = get_settings()
    brand = get_brand_profile()
    chosen_tone = (tone or settings.outreach_tone or "english").lower()

    name = (lead.get("name") or "there").strip()
    niche_key = lead.get("niche") or "startups"
    niche_info = NICHES.get(niche_key, NICHES["startups"])
    niche_label = str(niche_info["label"])
    offer = str(niche_info["offer"])
    location = (lead.get("location") or "India").strip()

    hook = _build_specific_hook(lead, chosen_tone)

    if chosen_tone == "marathi":
        initial_dm = (
            f"Namaskar {name} team,\n\n"
            f"{hook}\n\n"
            f"Mi {brand['founder']} ({brand['name']}, {brand['location']}). Amhi {niche_label} businesses na {offer} dware growth karnyas madat karto.\n\n"
            f"Tumchya sathi ek 2-min free custom audit/concept pathvu ka? No obligation!"
        )
        followup_1 = (
            f"Namaskar {name} team, mazya adichya message var ek chhota follow-up!\n\n"
            f"{name} sathi manual kam kami karun leads automate karnya babat ek quick idea tayar ahe ({offer}). "
            f"Pathvu ka ithe kinva {brand['email']} var?"
        )
        followup_2 = (
            f"Hi {name} team — {brand['name']} kadun last quick check-in.\n\n"
            f"Jevha tumhi {name} chi website kinva automation upgrade karaycha vichar karal, teva nakki ping kara ({brand['website']}). {location} madhil tumchya business sathi shubhechha!"
        )
    elif chosen_tone == "hinglish":
        initial_dm = (
            f"Hi {name} team,\n\n"
            f"{hook}\n\n"
            f"Main {brand['founder']} hoon {brand['name']} ({brand['location']}) se. Hum {niche_label} businesses ko {offer} se scale karne mein help karte hain.\n\n"
            f"Kya main aapke liye ek quick 2-min custom audit/mockup share karun? No strings attached."
        )
        followup_1 = (
            f"Hi {name} team, bas pichhle message par ek quick follow-up!\n\n"
            f"Maine {name} ke liye ek chhota concept banaya hai ki {offer} se manual work aur missed inquiries kaise kam ho sakti hain. "
            f"Yahin share karun ya {brand['email']} par?"
        )
        followup_2 = (
            f"Hey {name} team — {brand['name']} ki taraf se ek final check-in.\n\n"
            f"Jab bhi aap {name} ke digital presence ya workflow automation ko upgrade karein, humein zaroor batayein ({brand['website']}). Wishing you great growth in {location}!"
        )
    else:
        initial_dm = (
            f"Hi {name} team,\n\n"
            f"{hook}\n\n"
            f"I'm {brand['founder']} from {brand['name']} ({brand['location']}). We help {niche_label} across India scale with {offer}.\n\n"
            f"Happy to share a quick 2-min personalized audit/mockup for {name}—no strings attached. Should I send it over?"
        )
        followup_1 = (
            f"Hi {name} team, just bubbling this up in case my earlier message got buried!\n\n"
            f"I put together a quick concept on how {name} can automate lead capture & save manual team hours using {offer}. "
            f"Let me know if you'd like me to share it here or on {brand['email']}."
        )
        followup_2 = (
            f"Hey {name} team — final quick check-in from {brand['name']}.\n\n"
            f"Whenever you plan to upgrade {name}'s web presence or automate customer workflows, feel free to ping us here or at {brand['website']}. Wishing you great growth in {location}!"
        )

    return {
        "outreach_message": initial_dm,
        "followup_1_message": followup_1,
        "followup_2_message": followup_2,
    }


def advance_outreach_status(lead_id: int, step: str) -> Dict[str, Any] | None:
    """Record outreach or follow-up completion and schedule the next follow-up date."""
    lead = get_lead(lead_id)
    if not lead:
        return None

    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    if step == "initial":
        next_fu = (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated = update_lead(
            lead_id,
            {
                "status": "outreach_sent",
                "last_contacted_at": now_iso,
                "next_followup_at": next_fu,
            },
        )
        log_activity("outreach", f"Initial outreach marked sent for {lead['name']}")
        return updated

    if step == "followup_1":
        next_fu = (now + timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated = update_lead(
            lead_id,
            {
                "status": "followup_1_sent",
                "last_contacted_at": now_iso,
                "next_followup_at": next_fu,
            },
        )
        log_activity("outreach", f"Follow-up 1 marked sent for {lead['name']}")
        return updated

    if step == "followup_2":
        updated = update_lead(
            lead_id,
            {
                "status": "followup_2_sent",
                "last_contacted_at": now_iso,
                "next_followup_at": "",
            },
        )
        log_activity("outreach", f"Follow-up 2 marked sent for {lead['name']}")
        return updated

    return lead


def get_due_followups() -> List[Dict[str, Any]]:
    """Return leads whose next follow-up date is today or overdue."""
    today = today_local_str()
    candidates = list_leads(limit=300)
    due: List[Dict[str, Any]] = []
    for lead in candidates:
        if lead["status"] in ("outreach_sent", "followup_1_sent"):
            next_at = (lead.get("next_followup_at") or "")[:10]
            if next_at and next_at <= today:
                due.append(lead)
    return due


def send_email_outreach(lead_id: int, subject: str, body: str) -> Dict[str, Any]:
    """Send an outreach email using configured SMTP credentials."""
    lead = get_lead(lead_id)
    if not lead:
        return {"ok": False, "error": "Lead not found."}
    to_email = (lead.get("email") or "").strip()
    if not to_email:
        return {"ok": False, "error": "Lead has no email address."}

    s = get_settings()
    brand = get_brand_profile()
    if not s.smtp_host or not s.smtp_user or not s.smtp_password:
        return {
            "ok": False,
            "error": "SMTP settings are not configured in Settings.",
        }

    try:
        msg = EmailMessage()
        msg["Subject"] = subject.strip() or f"Quick idea for {lead['name']} — {brand['name']}"
        msg["From"] = f"{s.smtp_from_name} <{s.smtp_user}>"
        msg["To"] = to_email
        msg.set_content(body)

        if s.smtp_port == 465:
            with smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=15) as server:
                server.login(s.smtp_user, s.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as server:
                server.starttls()
                server.login(s.smtp_user, s.smtp_password)
                server.send_message(msg)

        step = "initial"
        if lead["status"] == "outreach_sent":
            step = "followup_1"
        elif lead["status"] == "followup_1_sent":
            step = "followup_2"
        advance_outreach_status(lead_id, step)
        log_activity("outreach", f"Email sent to {lead['name']} ({to_email})")
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
