# Instagram Marketing & Lead-Gen Agent (Client-Ready)

A **100% free, local-first Python automation & web dashboard** built for **ScriptedWebs** (and rebrandable for any client from Settings).

## What It Does (Zero Paid APIs Needed)
1. **Lead-Worthy Business Discovery Across Any Location in India:**
   - Niches: `D2C Brands`, `Clinics`, `Real Estate`, `Startups`, `Restaurants`, `Enterprises`.
   - Automatically filters out listicles, directories (`Justdial`, `Practo`, `Zomato`, etc.), and news/blog articles.
   - Deep-audits each business website + `/contact` + `JSON-LD` schema to extract **email, phone, Instagram handle, tech stack** (`Shopify`, `WooCommerce`, `WordPress`, `Wix`, `Razorpay`, `WhatsApp Widget`, `Booking`), and computes an **Opportunity Score**.
2. **Hyper-Personalized Outreach & Follow-Ups:**
   - Writes custom Initial DM, Day-3 Follow-Up 1, and Day-7 Follow-Up 2 in **English**, **Hinglish**, or **Marathi** using the lead's detected tech stack and digital gaps.
   - Optional SMTP email outreach when a business email is found.
3. **Daily Instagram Posts + 1080×1080 PNG Graphics:**
   - Auto-generates daily niche posts and branded 1080×1080 PNG images locally via Pillow.
4. **Official Meta / Instagram Graph API Integration:**
   - Auto-publishes daily posts (`IG_USER_ID` + `META_ACCESS_TOKEN`).
   - **Comment-to-Lead Sync:** Scans comments for CTA keywords (`D2C`, `CLINIC`, `REALTY`, `MVP`, `FOOD`, `AUTOMATE`, `DEMO`, `INFO`, `PRICE`), replies politely once, and adds commenters as hot leads in the CRM.

## Client 1-Click Start (Windows)
1. Double-click **`START_DASHBOARD.bat`** (automatically installs dependencies on first run and opens **http://127.0.0.1:8000**).
2. Double-click **`RUN_DAILY_ONCE.bat`** (or schedule it in Windows Task Scheduler) to run one full daily cycle without keeping the browser open.

## Official Instagram Graph API Setup
1. Ensure your Instagram account is a **Business** (or Creator) account linked to a **Facebook Page**.
2. Generate a Meta Graph API token with `instagram_basic` and `instagram_content_publish` (plus `instagram_manage_comments` if using Comment-to-Lead sync).
3. Add a free **ImgBB API key** (or `PUBLIC_BASE_URL` via ngrok) in **Brand & API Settings** so locally generated PNGs have a public HTTPS URL required by Meta's API.
4. Click **Test IG Connection** and **Save All Settings**.
