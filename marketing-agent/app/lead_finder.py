"""High-accuracy lead discovery across India using Web Search, OpenStreetMap, JSON-LD & Deep Site Audits."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS

from app.config import NICHES

USER_AGENT = "ScriptedWebsMarketingAgent/2.0 (+https://scriptedwebs.com)"
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
IG_RE = re.compile(r"https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)/?", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\-\s]?)?[6-9]\d{9}(?!\d)")

IGNORED_DOMAINS: Set[str] = {
    "justdial.com", "sulekha.com", "indiamart.com", "tradeindia.com", "exportersindia.com",
    "practo.com", "lybrate.com", "1mg.com", "pharmeasy.in", "apollo247.com",
    "zomato.com", "swiggy.com", "dineout.co.in", "eazydiner.com", "tripadvisor.in", "tripadvisor.com",
    "magicbricks.com", "99acres.com", "housing.com", "nobroker.in", "commonfloor.com", "squareyards.com",
    "ambitionbox.com", "glassdoor.co.in", "glassdoor.com", "linkedin.com", "facebook.com",
    "youtube.com", "wikipedia.org", "reddit.com", "quora.com", "pinterest.com", "x.com", "twitter.com",
    "clutch.co", "goodfirms.co", "crunchbase.com", "tracxn.com", "zaubacorp.com", "tofler.in",
    "timesofindia.indiatimes.com", "hindustantimes.com", "indianexpress.com", "economictimes.indiatimes.com",
    "livemint.com", "ndtv.com", "yourstory.com", "inc42.com", "entrackr.com", "forbes.com", "medium.com",
    "startupindia.gov.in", "shiksha.com", "collegedunia.com", "yelp.com", "yellowpages.in",
    "google.com", "maps.google.com", "bing.com", "amazon.in", "flipkart.com", "nykaa.com",
}

IGNORED_IG_HANDLES: Set[str] = {
    "p", "reel", "reels", "explore", "stories", "accounts", "tv", "share", "about", "directory",
}

LISTICLE_TITLE_RE = re.compile(
    r"(?:\btop\s+\d+|\bbest\s+\d+|\d+\s+best|\blist\s+of\b|\bnear\s+me\b|\bdirectory\b|"
    r"\bhospitals\s+in\b|\bclinics\s+in\b|\brestaurants\s+in\b|\bstartups\s+in\b|"
    r"\bbrands\s+in\b|\bcompanies\s+in\b|\breal\s+estate\s+in\b|\bhow\s+to\b|\bwhat\s+is\b|"
    r"\btop\s+(?:clinics|hospitals|restaurants|startups|brands|builders|agencies|companies)\b|"
    r"\bbest\s+(?:clinics|hospitals|restaurants|startups|brands|builders|agencies|companies)\b)",
    re.I,
)

GENERIC_NAMES: Set[str] = {
    "hospitals", "hospital", "clinics", "clinic", "restaurants", "restaurant",
    "startups", "startup", "real estate", "d2c brands", "enterprises", "builders",
    "doctors", "home", "contact", "about us", "india",
}

BAD_URL_PATHS = ("/blog/", "/news/", "/article/", "/articles/", "/top-", "/best-", "/category/", "/tag/", "/list/")


def _clean_domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _is_ignored_domain(domain: str) -> bool:
    if not domain:
        return True
    if domain in IGNORED_DOMAINS:
        return True
    return any(domain.endswith("." + bad) or bad in domain for bad in IGNORED_DOMAINS if "." in bad)


def _extract_ig_handle(text: str) -> str:
    for match in IG_RE.finditer(text or ""):
        handle = match.group(1).strip("/").lower()
        if handle and handle not in IGNORED_IG_HANDLES and not handle.startswith("explore"):
            return f"@{handle}"
    return ""


def _extract_email(text: str) -> str:
    for email in EMAIL_RE.findall(text or ""):
        low = email.lower()
        if not any(
            bad in low
            for bad in (
                "example.com", "sentry", "wixpress", ".png", ".jpg", ".jpeg", ".webp",
                "schema.org", "noreply", "no-reply", "your@email", "email@domain",
            )
        ):
            return low
    return ""


def is_worthy_business_candidate(title: str, href: str) -> bool:
    """Filter out listicles, directories, news articles, and generic category pages."""
    clean_title = (title or "").strip()
    if len(clean_title) < 3 or len(clean_title) > 95:
        return False
    if clean_title.lower() in GENERIC_NAMES:
        return False
    if LISTICLE_TITLE_RE.search(clean_title):
        return False

    low_href = (href or "").lower()
    if any(seg in low_href for seg in BAD_URL_PATHS):
        return False
    domain = _clean_domain(href)
    if _is_ignored_domain(domain):
        return False
    if domain.endswith(".gov.in") or domain.endswith(".nic.in") or domain.endswith(".edu.in"):
        return False
    return True


def _detect_tech_stack(html_lower: str) -> List[str]:
    stack: List[str] = []
    checks = [
        ("Shopify", ("cdn.shopify.com", "myshopify.com", "shopify-section")),
        ("WooCommerce", ("woocommerce", "wc-block")),
        ("WordPress", ("wp-content/", "wp-includes/")),
        ("Wix", ("wixstatic.com", "wix.com")),
        ("Webflow", ("webflow.com", "w-webflow-badge")),
        ("Next.js/React", ("__next_data__", "_next/static")),
        ("Razorpay", ("checkout.razorpay.com", "razorpay")),
        ("WhatsApp Widget", ("wa.me/", "api.whatsapp.com", "whatsapp")),
        ("Booking/Calendly", ("calendly.com", "practo.com/book", "book-appointment", "zoho.in/bookings")),
        ("Chat/CRM Widget", ("intercom", "tidio", "tawk.to", "hubspot", "freshchat", "zoho.com/salesiq")),
    ]
    for label, markers in checks:
        if any(m in html_lower for m in markers):
            stack.append(label)
    return stack


def _parse_json_ld(soup: BeautifulSoup) -> Dict[str, str]:
    info = {"email": "", "phone": "", "instagram": "", "description": ""}
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for obj in items:
            if not isinstance(obj, dict):
                continue
            if not info["email"] and isinstance(obj.get("email"), str):
                info["email"] = _extract_email(obj["email"])
            if not info["phone"] and isinstance(obj.get("telephone"), str):
                m = PHONE_RE.search(obj["telephone"])
                if m:
                    info["phone"] = m.group(0)
            if not info["description"] and isinstance(obj.get("description"), str):
                info["description"] = obj["description"].strip()[:160]
            same_as = obj.get("sameAs")
            if isinstance(same_as, list):
                joined = " ".join(str(x) for x in same_as)
                ig = _extract_ig_handle(joined)
                if ig and not info["instagram"]:
                    info["instagram"] = ig
            elif isinstance(same_as, str) and not info["instagram"]:
                info["instagram"] = _extract_ig_handle(same_as)
    return info


def audit_website(url: str, niche_key: str = "startups") -> Dict[str, Any]:
    """Deep-audit business homepage + /contact page for tech stack, gaps, and verified contacts."""
    if not url:
        return {
            "email": "",
            "instagram_handle": "",
            "phone": "",
            "tech_stack": "No Website",
            "site_summary": "",
            "audit_notes": "No dedicated website listed — high opportunity for web presence & automation.",
            "opportunity_score": 86,
        }

    notes: List[str] = []
    score = 48
    email = ""
    ig = ""
    phone = ""
    tech_list: List[str] = []
    site_summary = ""

    if not url.lower().startswith("https://"):
        notes.append("No HTTPS")
        score += 14

    base_domain = _clean_domain(url)
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=5,
            allow_redirects=True,
        )
        if resp.status_code >= 400:
            return {
                "email": "",
                "instagram_handle": "",
                "phone": "",
                "tech_stack": f"HTTP {resp.status_code}",
                "site_summary": "",
                "audit_notes": f"Website returned HTTP {resp.status_code} (broken or blocked page)",
                "opportunity_score": 78,
            }
        html = resp.text[:180000]
        html_lower = html.lower()
        soup = BeautifulSoup(html, "html.parser")

        meta_desc = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        if meta_desc and meta_desc.get("content"):
            site_summary = str(meta_desc.get("content")).strip()[:160]
        elif soup.title and soup.title.string:
            site_summary = soup.title.string.strip()[:140]

        ld = _parse_json_ld(soup)
        email = ld["email"]
        phone = ld["phone"]
        ig = ld["instagram"]
        if not site_summary and ld["description"]:
            site_summary = ld["description"]

        if not soup.find("meta", attrs={"name": re.compile("viewport", re.I)}):
            notes.append("Missing mobile viewport tag")
            score += 12

        links_list = [a.get("href", "") for a in soup.find_all("a", href=True)]
        links = " ".join(links_list)
        full_text = f"{links}\n{soup.get_text(' ', strip=True)[:6000]}"

        email = email or _extract_email(full_text)
        ig = ig or _extract_ig_handle(links)
        if not phone:
            for href in links_list:
                if href.lower().startswith("tel:"):
                    tm = PHONE_RE.search(href)
                    if tm:
                        phone = tm.group(0)
                        break
        if not phone:
            pm = PHONE_RE.search(full_text)
            if pm:
                phone = pm.group(0)

        # Follow up to 2 contact/about pages if email or IG handle is still missing
        if not email or not ig:
            contact_urls: List[str] = []
            for href in links_list:
                low_h = href.lower()
                if any(k in low_h for k in ("contact", "about", "reach-us", "get-in-touch")):
                    full_u = urljoin(resp.url, href)
                    if _clean_domain(full_u) == base_domain and full_u not in contact_urls:
                        contact_urls.append(full_u)
                if len(contact_urls) >= 2:
                    break

            for cu in contact_urls:
                try:
                    c_resp = requests.get(cu, headers={"User-Agent": USER_AGENT}, timeout=4)
                    c_soup = BeautifulSoup(c_resp.text[:100000], "html.parser")
                    c_links = " ".join(a.get("href", "") for a in c_soup.find_all("a", href=True))
                    c_text = f"{c_links}\n{c_soup.get_text(' ', strip=True)[:4000]}"
                    email = email or _extract_email(c_text)
                    ig = ig or _extract_ig_handle(c_links)
                    if not phone:
                        pm2 = PHONE_RE.search(c_text)
                        if pm2:
                            phone = pm2.group(0)
                except Exception:
                    continue

        tech_list = _detect_tech_stack(html_lower)

        if not ig:
            notes.append("No Instagram link on website")
            score += 6
        if not any(t in tech_list for t in ("WhatsApp Widget", "Booking/Calendly", "Chat/CRM Widget")):
            notes.append("No visible chat/WhatsApp/booking automation")
            score += 12
        if any(t in tech_list for t in ("WordPress", "Wix")):
            notes.append(f"Built on {tech_list[0]} (upgrade/automation potential)")
            score += 7
        if resp.elapsed.total_seconds() > 2.5:
            notes.append("Slow page load (>2.5s)")
            score += 8

        # Boost if contact channels are verified (makes lead actually reachable!)
        if ig:
            score += 8
        if email:
            score += 6
        if phone:
            score += 4

        # Check niche alignment
        niche_kws: List[str] = list(NICHES.get(niche_key, {}).get("niche_keywords", []))  # type: ignore[arg-type]
        if niche_kws and not any(kw in full_text.lower() for kw in niche_kws):
            score -= 14
            notes.append("Weak niche keyword match on homepage")

    except Exception:
        notes.append("Website slow or unreachable")
        score += 12

    if not notes:
        notes.append("Active site; pitch AI workflow & conversion upgrades")

    return {
        "email": email,
        "instagram_handle": ig,
        "phone": phone,
        "tech_stack": ", ".join(tech_list) if tech_list else "Custom / Unknown",
        "site_summary": site_summary,
        "audit_notes": "; ".join(notes),
        "opportunity_score": max(15, min(98, score)),
    }


def _search_osm_overpass(niche_key: str, location: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Query Nominatim + Overpass API for real local business POIs in any Indian city/area."""
    niche_info = NICHES.get(niche_key, NICHES["startups"])
    osm_tags: List[Tuple[str, str]] = list(niche_info.get("osm_tags", []))  # type: ignore[arg-type]
    if not osm_tags:
        return []

    results: List[Dict[str, Any]] = []
    try:
        geo = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": f"{location}, India", "format": "json", "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=6,
        )
        geo.raise_for_status()
        places = geo.json()
        if not places:
            return []
        lat = float(places[0]["lat"])
        lon = float(places[0]["lon"])

        tag_clauses = "".join(
            f'node["{k}"="{v}"](around:9000,{lat},{lon});way["{k}"="{v}"](around:9000,{lat},{lon});'
            for k, v in osm_tags[:2]
        )
        overpass_q = f"[out:json][timeout:12];({tag_clauses});out center {max(limit * 3, 20)};"
        ov = requests.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": overpass_q},
            headers={"User-Agent": USER_AGENT},
            timeout=14,
        )
        ov.raise_for_status()
        elements = ov.json().get("elements", [])
        for el in elements:
            tags = el.get("tags", {})
            name = (tags.get("name") or "").strip()
            if not name or name.lower() in GENERIC_NAMES or len(name) < 3:
                continue
            website = (tags.get("website") or tags.get("contact:website") or "").strip()
            if website and not website.startswith(("http://", "https://")):
                website = "https://" + website
            if website and _is_ignored_domain(_clean_domain(website)):
                website = ""
            phone = (tags.get("phone") or tags.get("contact:phone") or "").strip()
            email = (tags.get("email") or tags.get("contact:email") or "").strip()
            ig = _extract_ig_handle(tags.get("contact:instagram", "") or tags.get("instagram", ""))
            if not ig and tags.get("contact:instagram") and not tags["contact:instagram"].startswith("http"):
                handle = tags["contact:instagram"].lstrip("@").strip()
                if handle:
                    ig = f"@{handle}"

            results.append(
                {
                    "name": name,
                    "niche": niche_key,
                    "location": location,
                    "website": website,
                    "instagram_handle": ig,
                    "email": email,
                    "phone": phone,
                    "source": "OpenStreetMap",
                }
            )
            if len(results) >= limit:
                break
    except Exception:
        return results

    return results


def _search_duckduckgo(niche_key: str, location: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Search DuckDuckGo for verified business websites & Instagram profiles across India."""
    niche_info = NICHES.get(niche_key, NICHES["startups"])
    terms: List[str] = list(niche_info.get("search_terms", [niche_key]))  # type: ignore[arg-type]

    queries = [
        f'{terms[0]} "{location}" India "contact" -top -best',
        f'site:instagram.com "{location}" {terms[0]}',
    ]
    if len(terms) > 1:
        queries.append(f'{terms[1]} "{location}" India -justdial -practo -zomato')

    leads: List[Dict[str, Any]] = []
    seen_keys = set()

    try:
        with DDGS() as ddgs:
            for q in queries:
                try:
                    hits = list(ddgs.text(q, region="in-en", max_results=12))
                except Exception:
                    continue
                for hit in hits:
                    href = (hit.get("href") or "").strip()
                    title = (hit.get("title") or "").strip()
                    body = (hit.get("body") or "").strip()
                    if not title or not href:
                        continue

                    domain = _clean_domain(href)
                    ig_handle = ""
                    website = href

                    if "instagram.com" in domain:
                        ig_handle = _extract_ig_handle(href)
                        website = ""
                        if not ig_handle:
                            continue
                    elif not is_worthy_business_candidate(title, href):
                        continue

                    clean_name = re.split(r"\s*[|\-–—:]\s*", title)[0].strip()
                    clean_name = re.sub(r"\s*\(@[^)]+\)\s*", "", clean_name).strip()
                    if len(clean_name) < 3 or len(clean_name) > 80 or clean_name.lower() in GENERIC_NAMES:
                        continue
                    if LISTICLE_TITLE_RE.search(clean_name):
                        continue

                    dedupe = (clean_name.lower(), domain if website else ig_handle)
                    if dedupe in seen_keys:
                        continue
                    seen_keys.add(dedupe)

                    leads.append(
                        {
                            "name": clean_name,
                            "niche": niche_key,
                            "location": location,
                            "website": website,
                            "instagram_handle": ig_handle,
                            "email": _extract_email(body),
                            "phone": (PHONE_RE.search(body).group(0) if PHONE_RE.search(body) else ""),
                            "source": "Web Search",
                        }
                    )
                    if len(leads) >= limit:
                        return leads
    except Exception:
        pass

    return leads


def discover_leads(
    niche_key: str,
    location: str,
    limit: int = 10,
    audit_sites: bool = True,
) -> List[Dict[str, Any]]:
    """Discover, audit, and rank lead-worthy businesses for any Indian location and niche."""
    if niche_key not in NICHES:
        niche_key = "startups"
    location = (location or "Pune, Maharashtra").strip()
    limit = max(1, min(25, limit))

    # Over-fetch slightly so post-audit quality filtering still yields enough worthy leads
    fetch_cap = min(30, max(limit * 2, 10))
    web_leads = _search_duckduckgo(niche_key, location, limit=fetch_cap)
    osm_leads = _search_osm_overpass(niche_key, location, limit=max(6, limit))

    combined: List[Dict[str, Any]] = []
    seen = set()
    for item in web_leads + osm_leads:
        key = item["name"].lower()
        if key in seen:
            continue
        seen.add(key)
        combined.append(item)

    enriched: List[Dict[str, Any]] = []
    for lead in combined:
        if audit_sites:
            audit = audit_website(lead.get("website", ""), niche_key=niche_key)
            lead["email"] = lead.get("email") or audit["email"]
            lead["instagram_handle"] = lead.get("instagram_handle") or audit["instagram_handle"]
            lead["phone"] = lead.get("phone") or audit["phone"]
            lead["tech_stack"] = audit["tech_stack"]
            lead["site_summary"] = audit["site_summary"]
            lead["audit_notes"] = audit["audit_notes"]
            lead["opportunity_score"] = audit["opportunity_score"]
        else:
            lead["tech_stack"] = "Not audited"
            lead["site_summary"] = ""
            lead["audit_notes"] = "Pending website audit"
            lead["opportunity_score"] = 65 if lead.get("website") else 80

        # Lead-worthiness gate: keep leads that are either from verified OSM POI or have >=50 score and a real channel
        has_channel = bool(lead.get("website") or lead.get("instagram_handle") or lead.get("email") or lead.get("phone"))
        if has_channel and int(lead["opportunity_score"]) >= 45:
            enriched.append(lead)

    enriched.sort(key=lambda x: int(x.get("opportunity_score", 0)), reverse=True)
    return enriched[:limit]
