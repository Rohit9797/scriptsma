"""Daily Instagram content and 1080x1080 PNG graphic generator (supports dynamic client brand)."""

from __future__ import annotations

import textwrap
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from PIL import Image, ImageDraw, ImageFont

from app.config import GENERATED_POSTS_DIR, get_brand_profile, get_settings

CONTENT_TEMPLATES: List[Dict[str, str]] = [
    {
        "pillar": "D2C Growth",
        "target_niche": "d2c_brands",
        "title": "D2C Storefront + AI Order Automation",
        "headline": "Stop Losing D2C Orders in Manual DMs",
        "subheadline": "High-speed custom storefronts paired with automated order tracking, WhatsApp alerts, and CRM retention workflows.",
        "cta_text": "DM 'D2C' for a free storefront audit",
        "caption": (
            "Running a D2C brand in India? If your team spends hours replying to order status DMs and fixing slow checkout pages, you are leaving revenue on the table.\n\n"
            "At {brand_name}, we engineer fast custom D2C web experiences + AI workflows that automate customer follow-ups and boost repeat orders.\n\n"
            "DM us 'D2C' or reach out at {brand_email} to audit your digital stack."
        ),
        "hashtags": "#{brand_tag} #D2CIndia #EcommerceGrowth #AIAutomation #WebEngineering #IndianBrands",
    },
    {
        "pillar": "Clinic Tech",
        "target_niche": "clinics",
        "title": "Automated Clinic Booking & Follow-Ups",
        "headline": "Never Miss a Patient Inquiry After Hours",
        "subheadline": "Modern clinic websites with instant appointment booking, automated reminders, and smart patient follow-ups.",
        "cta_text": "DM 'CLINIC' for a demo",
        "caption": (
            "Patients search Google and Instagram before choosing a clinic. An outdated website—or slow reply on WhatsApp—means lost bookings.\n\n"
            "{brand_name} builds high-trust healthcare web experiences with automated appointment scheduling and reminder workflows.\n\n"
            "Want this for your clinic? DM 'CLINIC' or visit {brand_website}."
        ),
        "hashtags": "#{brand_tag} #ClinicMarketing #HealthcareTech #DigitalIndia #WebDevelopment",
    },
    {
        "pillar": "Real Estate CRM",
        "target_niche": "real_estate",
        "title": "Instant Real Estate Lead Qualification",
        "headline": "Respond to Property Leads in 30 Seconds",
        "subheadline": "Replace messy spreadsheets with high-converting project landing pages and AI lead-routing pipelines.",
        "cta_text": "DM 'REALTY' to automate leads",
        "caption": (
            "In Real Estate, the first team to respond wins the site visit.\n\n"
            "We help developers and property consultants launch sleek project portals connected to instant AI lead qualification and automated follow-up sequences.\n\n"
            "DM 'REALTY' or email {brand_email} to upgrade your sales funnel."
        ),
        "hashtags": "#{brand_tag} #RealEstateIndia #PropTech #LeadAutomation #CRM #DigitalGrowth",
    },
    {
        "pillar": "Startup MVP",
        "target_niche": "startups",
        "title": "Ship Your Startup MVP Faster",
        "headline": "Build Scalable Software Without Delays",
        "subheadline": "From concept to launch-ready web apps, APIs, and AI agents tailored for ambitious founders.",
        "cta_text": "DM 'MVP' to discuss your roadmap",
        "caption": (
            "Founders shouldn't waste months fighting brittle templates or manual ops.\n\n"
            "{brand_name} partners with startups across India to engineer production-grade web applications, custom software, and AI automation systems that scale.\n\n"
            "Building something new? DM 'MVP' or visit {brand_website}."
        ),
        "hashtags": "#{brand_tag} #IndianStartups #SaaSIndia #MVPLaunch #SoftwareEngineering #AIBuilders",
    },
    {
        "pillar": "Restaurant Growth",
        "target_niche": "restaurants",
        "title": "Direct Table & Order Capture",
        "headline": "Own Your Restaurant Guests Directly",
        "subheadline": "Custom mobile-first menus, direct table reservations, and automated guest review & loyalty follow-ups.",
        "cta_text": "DM 'FOOD' to cut commissions",
        "caption": (
            "Great restaurants shouldn't rely 100% on third-party aggregator apps for repeat customers.\n\n"
            "We design fast restaurant websites with direct booking/ordering flows and automated guest follow-ups that bring diners back.\n\n"
            "DM 'FOOD' for a quick walkthrough tailored to your brand."
        ),
        "hashtags": "#{brand_tag} #RestaurantMarketing #HospitalityTech #CloudKitchenIndia #WebDesign",
    },
    {
        "pillar": "Enterprise Automation",
        "target_niche": "enterprises",
        "title": "Custom ERP/CRM & AI Workflows",
        "headline": "Eliminate Repetitive Ops With AI Workflows",
        "subheadline": "Connect internal tools, automate reporting, and ship custom enterprise portals built around your exact operations.",
        "cta_text": "DM 'AUTOMATE' for an architecture call",
        "caption": (
            "Growing enterprises lose hundreds of hours every month to disconnected spreadsheets and manual approvals.\n\n"
            "{brand_name} designs custom software, ERP/CRM integrations, and practical AI workflow automations built for real operational ROI.\n\n"
            "Write to {brand_email} or DM 'AUTOMATE'."
        ),
        "hashtags": "#{brand_tag} #EnterpriseTech #BusinessAutomation #ERP #CustomSoftware #DigitalTransformation",
    },
]

PALETTES = {
    "d2c_brands": ((15, 23, 42), (236, 72, 153)),
    "clinics": ((12, 34, 53), (20, 184, 166)),
    "real_estate": ((23, 23, 38), (245, 158, 11)),
    "startups": ((17, 24, 39), (99, 102, 241)),
    "restaurants": ((38, 18, 18), (249, 115, 22)),
    "enterprises": ((15, 23, 42), (56, 189, 248)),
}


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_instagram_card(
    headline: str,
    subheadline: str,
    cta_text: str,
    pillar: str,
    target_niche: str = "startups",
    filename: Optional[str] = None,
) -> str:
    """Render a 1080x1080 branded PNG graphic for Instagram and return its relative filename."""
    brand = get_brand_profile()
    bg_color, accent = PALETTES.get(target_niche, ((15, 23, 42), (99, 102, 241)))
    size = 1080
    img = Image.new("RGB", (size, size), color=bg_color)
    draw = ImageDraw.Draw(img)

    draw.ellipse([720, -140, 1220, 360], fill=tuple(min(255, c + 18) for c in bg_color))
    draw.ellipse([-180, 720, 360, 1260], fill=tuple(min(255, c + 12) for c in bg_color))

    draw.rectangle([72, 72, 168, 82], fill=accent)
    font_brand = _load_font(30, bold=True)
    font_badge = _load_font(26, bold=True)
    font_head = _load_font(66, bold=True)
    font_sub = _load_font(34, bold=False)
    font_cta = _load_font(30, bold=True)
    font_footer = _load_font(25, bold=False)

    draw.text((72, 102), brand["name"].upper(), font=font_brand, fill=(248, 250, 252))

    badge_text = f"  {pillar.upper()}  "
    bbox = draw.textbbox((0, 0), badge_text, font=font_badge)
    bw = bbox[2] - bbox[0] + 24
    bh = bbox[3] - bbox[1] + 22
    draw.rounded_rectangle([72, 180, 72 + bw, 180 + bh], radius=14, fill=accent)
    draw.text((84, 189), badge_text, font=font_badge, fill=(255, 255, 255))

    y = 285
    for line in textwrap.wrap(headline, width=22)[:4]:
        draw.text((72, y), line, font=font_head, fill=(255, 255, 255))
        y += 82

    y += 28
    for line in textwrap.wrap(subheadline, width=42)[:4]:
        draw.text((72, y), line, font=font_sub, fill=(203, 213, 225))
        y += 48

    cta_y = 805
    draw.rounded_rectangle([72, cta_y, 1008, cta_y + 92], radius=18, outline=accent, width=3)
    cta_display = cta_text.strip()
    while len(cta_display) > 12 and draw.textbbox((0, 0), cta_display, font=font_cta)[2] > 872:
        cta_display = cta_display[:-4].rstrip() + "..."
    draw.text((104, cta_y + 26), cta_display, font=font_cta, fill=(248, 250, 252))

    clean_site = brand["website"].replace("https://", "").replace("http://", "").rstrip("/")
    footer_left = f"{clean_site}  •  {brand['email']}"
    footer_right = f"{brand['location'].split(',')[0].strip()}, India"
    draw.line([72, 955, 1008, 955], fill=(51, 65, 85), width=2)
    draw.text((72, 980), footer_left[:52], font=font_footer, fill=(148, 163, 184))
    r_bbox = draw.textbbox((0, 0), footer_right, font=font_footer)
    r_w = r_bbox[2] - r_bbox[0]
    draw.text((max(680, 1008 - r_w), 980), footer_right, font=font_footer, fill=(148, 163, 184))

    out_name = filename or f"post_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.png"
    out_path = GENERATED_POSTS_DIR / out_name
    img.save(out_path, format="PNG")
    return out_name


def _maybe_enhance_with_openai(draft: Dict[str, str], custom_topic: str) -> Dict[str, str]:
    settings = get_settings()
    if not settings.openai_api_key or not custom_topic:
        return draft
    brand = get_brand_profile()
    try:
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            f"You write sharp Instagram marketing posts for {brand['name']} ({brand['location']}: {brand['tagline']}). "
                            "Return plain JSON with keys: headline (max 8 words), subheadline (max 18 words), cta_text (max 8 words), caption (max 90 words)."
                        ),
                    },
                    {"role": "user", "content": f"Topic: {custom_topic}. Niche: {draft['target_niche']}."},
                ],
                "temperature": 0.7,
            },
            timeout=12,
        )
        resp.raise_for_status()
        import json

        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content.strip().strip("`").replace("json\n", "", 1))
        for k in ("headline", "subheadline", "cta_text", "caption"):
            if parsed.get(k):
                draft[k] = str(parsed[k]).strip()
    except Exception:
        pass
    return draft


def generate_daily_post(
    target_niche: str = "",
    custom_topic: str = "",
    scheduled_date: str = "",
    day_index: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate a daily Instagram post and its 1080x1080 PNG card."""
    brand = get_brand_profile()
    brand_tag = "".join(ch for ch in brand["name"] if ch.isalnum()) or "ScriptedWebs"

    matched = [t for t in CONTENT_TEMPLATES if t["target_niche"] == target_niche]
    if matched:
        base = dict(matched[0])
    else:
        idx = (day_index if day_index is not None else datetime.now().timetuple().tm_yday) % len(CONTENT_TEMPLATES)
        base = dict(CONTENT_TEMPLATES[idx])

    base["caption"] = base["caption"].format(
        brand_name=brand["name"],
        brand_email=brand["email"],
        brand_website=brand["website"],
    )
    base["hashtags"] = base["hashtags"].format(brand_tag=brand_tag)

    if custom_topic.strip():
        base["title"] = custom_topic.strip()[:80]
        base["headline"] = custom_topic.strip()[:60]
        base["caption"] = (
            f"{custom_topic.strip()}\n\n"
            f"At {brand['name']} ({brand['location']}), we help businesses build scalable digital systems and practical workflow automation.\n\n"
            f"DM us or write to {brand['email']} to get started."
        )
        base = _maybe_enhance_with_openai(base, custom_topic.strip())

    image_filename = render_instagram_card(
        headline=base["headline"],
        subheadline=base["subheadline"],
        cta_text=base["cta_text"],
        pillar=base["pillar"],
        target_niche=base["target_niche"],
    )

    return {
        "title": base["title"],
        "pillar": base["pillar"],
        "target_niche": base["target_niche"],
        "headline": base["headline"],
        "subheadline": base["subheadline"],
        "cta_text": base["cta_text"],
        "caption": base["caption"],
        "hashtags": base["hashtags"],
        "image_path": image_filename,
        "scheduled_date": scheduled_date or datetime.now().strftime("%Y-%m-%d"),
        "status": "scheduled",
    }
