"""Configuration, dynamic client brand profile, niches, and India location presets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
GENERATED_POSTS_DIR = DATA_DIR / "generated_posts"
DB_PATH = DATA_DIR / "scriptedwebs_agent.db"
ENV_PATH = BASE_DIR / ".env"

DATA_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_POSTS_DIR.mkdir(parents=True, exist_ok=True)

if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

DEFAULT_BRAND_PROFILE = {
    "name": "ScriptedWebs",
    "tagline": "Digital Engineering, Web Apps & AI Automation Studio",
    "location": "Pune, Maharashtra, India",
    "website": "https://scriptedwebs.com",
    "email": "info@scriptedwebs.in",
    "founder": "Rohit Shinde",
    "services": [
        "Custom Websites & E-Commerce Platforms",
        "Scalable Custom Software & ERP/CRM Systems",
        "AI Assistants & Business Workflow Automation",
        "Digital Product Strategy & SEO Optimization",
    ],
}

NICHES: Dict[str, Dict[str, object]] = {
    "d2c_brands": {
        "label": "D2C Brands",
        "osm_tags": [("shop", "boutique"), ("shop", "cosmetics"), ("shop", "clothes")],
        "search_terms": ["D2C brand", "direct to consumer skincare brand", "Indian D2C brand"],
        "niche_keywords": ["shop", "cart", "product", "store", "order", "collection", "shipping", "brand"],
        "pain_points": [
            "slow product pages & checkout drop-offs",
            "manual WhatsApp/Instagram order handling",
            "lack of automated customer retention & CRM workflows",
        ],
        "offer": "high-converting D2C storefronts + AI order/CRM automation",
    },
    "clinics": {
        "label": "Clinics",
        "osm_tags": [("amenity", "clinic"), ("amenity", "dentist"), ("amenity", "doctors")],
        "search_terms": ["dental clinic", "skin clinic", "physiotherapy clinic", "eye clinic"],
        "niche_keywords": ["clinic", "doctor", "dental", "patient", "appointment", "treatment", "care", "derma"],
        "pain_points": [
            "missed patient inquiries after clinic hours",
            "manual appointment booking & reminders",
            "outdated or missing clinic website for Google local trust",
        ],
        "offer": "modern clinic website + automated appointment & patient follow-up system",
    },
    "real_estate": {
        "label": "Real Estate",
        "osm_tags": [("office", "estate_agent"), ("office", "property_management")],
        "search_terms": ["real estate developer", "property consultant", "real estate builders"],
        "niche_keywords": ["property", "real estate", "projects", "flats", "apartments", "rera", "builders", "homes"],
        "pain_points": [
            "slow lead response on property inquiries",
            "unorganized WhatsApp/spreadsheet lead tracking",
            "generic property listing experience without lead capture",
        ],
        "offer": "fast property showcase website + instant AI lead-qualification CRM",
    },
    "startups": {
        "label": "Startups",
        "osm_tags": [("office", "it"), ("office", "company")],
        "search_terms": ["tech startup", "SaaS startup", "AI software company"],
        "niche_keywords": ["saas", "platform", "software", "startup", "product", "api", "solution", "app"],
        "pain_points": [
            "MVP or landing page bottlenecks slowing user acquisition",
            "repetitive manual ops tasks eating founder bandwidth",
            "disconnected internal tools without workflow automation",
        ],
        "offer": "rapid MVP engineering, conversion-focused web app & AI ops automation",
    },
    "restaurants": {
        "label": "Restaurants",
        "osm_tags": [("amenity", "restaurant"), ("amenity", "cafe")],
        "search_terms": ["fine dining restaurant", "specialty cafe", "bistro restaurant"],
        "niche_keywords": ["menu", "dining", "cafe", "kitchen", "reserve", "table", "food", "restaurant"],
        "pain_points": [
            "heavy dependence on third-party aggregator commissions",
            "no direct online table/order capture on website",
            "manual review & repeat-customer follow-ups",
        ],
        "offer": "direct ordering & table booking web experience + automated guest follow-ups",
    },
    "enterprises": {
        "label": "Enterprises",
        "osm_tags": [("office", "company"), ("office", "corporate")],
        "search_terms": ["manufacturing company", "B2B enterprise solutions", "industrial company"],
        "niche_keywords": ["enterprise", "manufacturing", "industrial", "solutions", "b2b", "services", "company"],
        "pain_points": [
            "legacy internal portals & spreadsheet-heavy operations",
            "disconnected ERP/CRM processes across teams",
            "manual reporting & repetitive customer support workflows",
        ],
        "offer": "custom enterprise software, ERP/CRM integrations & AI workflow automation",
    },
}

INDIA_LOCATIONS: List[str] = [
    "Pune, Maharashtra",
    "Mumbai, Maharashtra",
    "Bengaluru, Karnataka",
    "Delhi NCR",
    "Hyderabad, Telangana",
    "Chennai, Tamil Nadu",
    "Ahmedabad, Gujarat",
    "Kolkata, West Bengal",
    "Jaipur, Rajasthan",
    "Surat, Gujarat",
    "Nagpur, Maharashtra",
    "Nashik, Maharashtra",
    "Indore, Madhya Pradesh",
    "Kochi, Kerala",
    "Chandigarh",
    "Noida, Uttar Pradesh",
    "Gurugram, Haryana",
    "Goa",
]


@dataclass
class Settings:
    brand_name: str
    brand_tagline: str
    brand_location: str
    brand_website: str
    brand_email: str
    brand_founder: str
    outreach_tone: str
    ig_user_id: str
    meta_access_token: str
    graph_api_version: str
    imgbb_api_key: str
    public_base_url: str
    openai_api_key: str
    gemini_api_key: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_from_name: str
    daily_run_hour: int
    daily_run_minute: int
    auto_publish_ig: bool
    auto_reply_comments: bool
    comment_keywords: List[str]
    default_location: str
    default_niches: List[str]


def get_settings() -> Settings:
    """Load current settings from .env and process environment."""
    file_vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}

    def _get(key: str, default: str = "") -> str:
        val = file_vals.get(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
        return os.environ.get(key, default).strip()

    raw_niches = _get(
        "DEFAULT_NICHES",
        "d2c_brands,clinics,real_estate,startups,restaurants,enterprises",
    )
    niches = [n.strip() for n in raw_niches.split(",") if n.strip() in NICHES]
    if not niches:
        niches = list(NICHES.keys())

    raw_kw = _get("COMMENT_KEYWORDS", "D2C,CLINIC,REALTY,MVP,FOOD,AUTOMATE,DEMO,INFO,PRICE")
    keywords = [k.strip().upper() for k in raw_kw.split(",") if k.strip()]

    try:
        smtp_port = int(_get("SMTP_PORT", "587"))
    except ValueError:
        smtp_port = 587

    try:
        run_hour = int(_get("DAILY_RUN_HOUR", "9"))
    except ValueError:
        run_hour = 9

    try:
        run_minute = int(_get("DAILY_RUN_MINUTE", "30"))
    except ValueError:
        run_minute = 30

    tone = _get("OUTREACH_TONE", "english").lower()
    if tone not in ("english", "hinglish", "marathi"):
        tone = "english"

    return Settings(
        brand_name=_get("BRAND_NAME", str(DEFAULT_BRAND_PROFILE["name"])),
        brand_tagline=_get("BRAND_TAGLINE", str(DEFAULT_BRAND_PROFILE["tagline"])),
        brand_location=_get("BRAND_LOCATION", str(DEFAULT_BRAND_PROFILE["location"])),
        brand_website=_get("BRAND_WEBSITE", str(DEFAULT_BRAND_PROFILE["website"])),
        brand_email=_get("BRAND_EMAIL", str(DEFAULT_BRAND_PROFILE["email"])),
        brand_founder=_get("BRAND_FOUNDER", str(DEFAULT_BRAND_PROFILE["founder"])),
        outreach_tone=tone,
        ig_user_id=_get("IG_USER_ID"),
        meta_access_token=_get("META_ACCESS_TOKEN"),
        graph_api_version=_get("GRAPH_API_VERSION", "v21.0"),
        imgbb_api_key=_get("IMGBB_API_KEY"),
        public_base_url=_get("PUBLIC_BASE_URL").rstrip("/"),
        openai_api_key=_get("OPENAI_API_KEY"),
        gemini_api_key=_get("GEMINI_API_KEY"),
        smtp_host=_get("SMTP_HOST"),
        smtp_port=smtp_port,
        smtp_user=_get("SMTP_USER"),
        smtp_password=_get("SMTP_PASSWORD"),
        smtp_from_name=_get(
            "SMTP_FROM_NAME",
            f"{_get('BRAND_FOUNDER', 'Rohit Shinde')} | {_get('BRAND_NAME', 'ScriptedWebs')}",
        ),
        daily_run_hour=max(0, min(23, run_hour)),
        daily_run_minute=max(0, min(59, run_minute)),
        auto_publish_ig=_get("AUTO_PUBLISH_IG", "false").lower() in ("1", "true", "yes", "on"),
        auto_reply_comments=_get("AUTO_REPLY_COMMENTS", "false").lower() in ("1", "true", "yes", "on"),
        comment_keywords=keywords,
        default_location=_get("DEFAULT_LOCATION", "Pune, Maharashtra"),
        default_niches=niches,
    )


def get_brand_profile() -> Dict[str, str]:
    """Return active brand profile dictionary (supports client rebranding)."""
    s = get_settings()
    return {
        "name": s.brand_name,
        "tagline": s.brand_tagline,
        "location": s.brand_location,
        "website": s.brand_website,
        "email": s.brand_email,
        "founder": s.brand_founder,
    }


BRAND_PROFILE = DEFAULT_BRAND_PROFILE


def save_env_settings(updates: Dict[str, str]) -> None:
    """Persist configuration updates into .env while preserving unrelated keys."""
    existing: Dict[str, str] = {}
    if ENV_PATH.exists():
        for k, v in dotenv_values(ENV_PATH).items():
            if v is not None:
                existing[k] = str(v)

    for key, value in updates.items():
        clean = str(value).replace("\n", " ").replace("\r", " ").strip()
        existing[key] = clean
        os.environ[key] = clean

    lines = [f"{k}={v}" for k, v in existing.items()]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
