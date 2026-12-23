"""SQLite persistence layer for leads, Instagram posts, and agent activity logs."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from app.config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_local_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(db_path or DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                niche TEXT NOT NULL,
                location TEXT NOT NULL,
                website TEXT DEFAULT '',
                instagram_handle TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                source TEXT DEFAULT '',
                tech_stack TEXT DEFAULT '',
                site_summary TEXT DEFAULT '',
                audit_notes TEXT DEFAULT '',
                opportunity_score INTEGER DEFAULT 50,
                status TEXT DEFAULT 'new',
                outreach_message TEXT DEFAULT '',
                followup_1_message TEXT DEFAULT '',
                followup_2_message TEXT DEFAULT '',
                last_contacted_at TEXT DEFAULT '',
                next_followup_at TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                pillar TEXT NOT NULL,
                target_niche TEXT DEFAULT '',
                headline TEXT NOT NULL,
                subheadline TEXT NOT NULL,
                cta_text TEXT NOT NULL,
                caption TEXT NOT NULL,
                hashtags TEXT NOT NULL,
                image_path TEXT DEFAULT '',
                public_image_url TEXT DEFAULT '',
                scheduled_date TEXT NOT NULL,
                status TEXT DEFAULT 'draft',
                ig_media_id TEXT DEFAULT '',
                error_message TEXT DEFAULT '',
                published_at TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                details TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS replied_comments (
                comment_id TEXT PRIMARY KEY,
                media_id TEXT NOT NULL,
                username TEXT DEFAULT '',
                comment_text TEXT DEFAULT '',
                replied_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
            CREATE INDEX IF NOT EXISTS idx_leads_niche ON leads(niche);
            CREATE INDEX IF NOT EXISTS idx_posts_date ON posts(scheduled_date);
            """
        )
        # Lightweight schema migration for existing DBs
        cols = {
            row[1]
            for row in conn.execute("PRAGMA table_info(leads)").fetchall()
        }
        if "tech_stack" not in cols:
            conn.execute("ALTER TABLE leads ADD COLUMN tech_stack TEXT DEFAULT ''")
        if "site_summary" not in cols:
            conn.execute("ALTER TABLE leads ADD COLUMN site_summary TEXT DEFAULT ''")


def log_activity(
    category: str,
    message: str,
    details: str = "",
    db_path: Optional[Path] = None,
) -> None:
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO activity_logs (category, message, details, created_at) VALUES (?, ?, ?, ?)",
            (category, message, details, utc_now_iso()),
        )


def list_logs(limit: int = 40, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def upsert_lead(lead: Dict[str, Any], db_path: Optional[Path] = None) -> Optional[int]:
    """Insert a lead if not already present by name+location or website; otherwise return None."""
    now = utc_now_iso()
    name = (lead.get("name") or "").strip()
    location = (lead.get("location") or "").strip()
    website = (lead.get("website") or "").strip()
    if not name:
        return None

    with get_conn(db_path) as conn:
        if website:
            existing = conn.execute(
                "SELECT id FROM leads WHERE lower(website) = lower(?) OR (lower(name) = lower(?) AND lower(location) = lower(?))",
                (website, name, location),
            ).fetchone()
        else:
            existing = conn.execute(
                "SELECT id FROM leads WHERE lower(name) = lower(?) AND lower(location) = lower(?)",
                (name, location),
            ).fetchone()

        if existing:
            return None

        cur = conn.execute(
            """
            INSERT INTO leads (
                name, niche, location, website, instagram_handle, email, phone,
                source, tech_stack, site_summary, audit_notes, opportunity_score, status,
                outreach_message, followup_1_message, followup_2_message,
                last_contacted_at, next_followup_at, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                lead.get("niche", "startups"),
                location,
                website,
                lead.get("instagram_handle", ""),
                lead.get("email", ""),
                lead.get("phone", ""),
                lead.get("source", ""),
                lead.get("tech_stack", ""),
                lead.get("site_summary", ""),
                lead.get("audit_notes", ""),
                int(lead.get("opportunity_score", 50)),
                lead.get("status", "new"),
                lead.get("outreach_message", ""),
                lead.get("followup_1_message", ""),
                lead.get("followup_2_message", ""),
                lead.get("last_contacted_at", ""),
                lead.get("next_followup_at", ""),
                lead.get("notes", ""),
                now,
                now,
            ),
        )
        return int(cur.lastrowid)


def list_leads(
    niche: str = "",
    status: str = "",
    search: str = "",
    limit: int = 200,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    query = "SELECT * FROM leads WHERE 1=1"
    params: List[Any] = []
    if niche:
        query += " AND niche = ?"
        params.append(niche)
    if status:
        query += " AND status = ?"
        params.append(status)
    if search:
        query += " AND (lower(name) LIKE ? OR lower(location) LIKE ? OR lower(website) LIKE ? OR lower(instagram_handle) LIKE ?)"
        pat = f"%{search.lower()}%"
        params.extend([pat, pat, pat, pat])
    query += " ORDER BY opportunity_score DESC, id DESC LIMIT ?"
    params.append(limit)

    with get_conn(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_lead(lead_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return dict(row) if row else None


def update_lead(lead_id: int, fields: Dict[str, Any], db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    allowed = {
        "name",
        "niche",
        "location",
        "website",
        "instagram_handle",
        "email",
        "phone",
        "tech_stack",
        "site_summary",
        "audit_notes",
        "opportunity_score",
        "status",
        "outreach_message",
        "followup_1_message",
        "followup_2_message",
        "last_contacted_at",
        "next_followup_at",
        "notes",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_lead(lead_id, db_path)

    updates["updated_at"] = utc_now_iso()
    assignments = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [lead_id]

    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE leads SET {assignments} WHERE id = ?", values)
    return get_lead(lead_id, db_path)


def delete_lead(lead_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
        return cur.rowcount > 0


def create_post(post: Dict[str, Any], db_path: Optional[Path] = None) -> int:
    now = utc_now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO posts (
                title, pillar, target_niche, headline, subheadline, cta_text,
                caption, hashtags, image_path, public_image_url, scheduled_date,
                status, ig_media_id, error_message, published_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                post["title"],
                post["pillar"],
                post.get("target_niche", ""),
                post["headline"],
                post["subheadline"],
                post["cta_text"],
                post["caption"],
                post["hashtags"],
                post.get("image_path", ""),
                post.get("public_image_url", ""),
                post.get("scheduled_date", today_local_str()),
                post.get("status", "scheduled"),
                post.get("ig_media_id", ""),
                post.get("error_message", ""),
                post.get("published_at", ""),
                now,
            ),
        )
        return int(cur.lastrowid)


def list_posts(limit: int = 100, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM posts ORDER BY scheduled_date DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_post(post_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
        return dict(row) if row else None


def update_post(post_id: int, fields: Dict[str, Any], db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    allowed = {
        "title",
        "pillar",
        "target_niche",
        "headline",
        "subheadline",
        "cta_text",
        "caption",
        "hashtags",
        "image_path",
        "public_image_url",
        "scheduled_date",
        "status",
        "ig_media_id",
        "error_message",
        "published_at",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_post(post_id, db_path)

    assignments = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [post_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE posts SET {assignments} WHERE id = ?", values)
    return get_post(post_id, db_path)


def delete_post(post_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        return cur.rowcount > 0


def get_dashboard_stats(db_path: Optional[Path] = None) -> Dict[str, Any]:
    today = today_local_str()
    with get_conn(db_path) as conn:
        total_leads = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        new_leads = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'new'").fetchone()[0]
        contacted = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE status IN ('outreach_sent', 'followup_1_sent', 'followup_2_sent')"
        ).fetchone()[0]
        replied = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE status IN ('replied', 'converted')"
        ).fetchone()[0]
        due_followups = conn.execute(
            """
            SELECT COUNT(*) FROM leads
            WHERE status IN ('outreach_sent', 'followup_1_sent')
              AND next_followup_at != ''
              AND substr(next_followup_at, 1, 10) <= ?
            """,
            (today,),
        ).fetchone()[0]
        total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        published_posts = conn.execute(
            "SELECT COUNT(*) FROM posts WHERE status = 'published'"
        ).fetchone()[0]
        scheduled_posts = conn.execute(
            "SELECT COUNT(*) FROM posts WHERE status IN ('scheduled', 'draft')"
        ).fetchone()[0]

    return {
        "total_leads": total_leads,
        "new_leads": new_leads,
        "contacted_leads": contacted,
        "replied_or_converted": replied,
        "due_followups": due_followups,
        "total_posts": total_posts,
        "published_posts": published_posts,
        "scheduled_posts": scheduled_posts,
    }


def has_replied_comment(comment_id: str, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM replied_comments WHERE comment_id = ?",
            (comment_id,),
        ).fetchone()
        return row is not None


def record_replied_comment(
    comment_id: str,
    media_id: str,
    username: str,
    comment_text: str,
    db_path: Optional[Path] = None,
) -> None:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO replied_comments (comment_id, media_id, username, comment_text, replied_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (comment_id, media_id, username, comment_text, utc_now_iso()),
        )
