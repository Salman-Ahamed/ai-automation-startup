"""Local lead collector.

Runs on the local computer (home internet), not on the VPS.

For every keyword in keywords.txt it:
  1. Collects active Bangladeshi ads from the public Meta Ad Library (MetaAdsCollector).
  2. Groups the ads by Facebook page and computes simple signals.
  3. Skips pages that were already sent recently.
  4. Reads the page's public contact details (facebook-pages-scraper).
  5. Validates Bangladeshi phone numbers (phonenumbers / libphonenumber).
  6. Sends one lead per page to the n8n webhook on the VPS (its HTTPS domain, protected by LEAD_TOKEN).

Usage:
  python collect.py                 # collect and send
  python collect.py --dry-run       # collect, but only print what would be sent
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import phonenumbers
from facebook_page_scraper import FacebookPageScraper

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "out"
STATE_DB = HERE / "state.sqlite3"

# Text that shows the business takes orders through messages.
MESSAGE_WORDS = [
    "inbox", "ইনবক্স", "message", "মেসেজ", "ম্যাসেজ", "msg",
    "whatsapp", "হোয়াটসঅ্যাপ", "অর্ডার করতে", "order korte", "dm",
]
MESSAGE_LINK_PARTS = ["m.me/", "messenger.com", "wa.me/", "api.whatsapp.com", "whatsapp.com"]


def load_env(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines from a .env file (no extra library needed)."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def log(message: str) -> None:
    stamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


# ---------------------------------------------------------------- state

def open_state() -> sqlite3.Connection:
    conn = sqlite3.connect(STATE_DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS sent_pages (page_id TEXT PRIMARY KEY, sent_at TEXT)"
    )
    return conn


def recently_sent(conn: sqlite3.Connection, page_id: str, days: int) -> bool:
    row = conn.execute("SELECT sent_at FROM sent_pages WHERE page_id = ?", (page_id,)).fetchone()
    if not row:
        return False
    sent_at = datetime.fromisoformat(row[0])
    return (datetime.now(timezone.utc) - sent_at).days < days


def mark_sent(conn: sqlite3.Connection, page_id: str) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO sent_pages (page_id, sent_at) VALUES (?, ?)",
        (page_id, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


# ---------------------------------------------------------------- step 1: ads

def collect_ads(keyword: str, country: str, max_ads: int, delay: float) -> list[dict]:
    OUT_DIR.mkdir(exist_ok=True)
    safe = re.sub(r"[^\w]+", "_", keyword).strip("_") or "keyword"
    out_file = OUT_DIR / f"ads_{safe}_{datetime.now():%Y%m%d_%H%M}.jsonl"
    cmd = [
        sys.executable, "-m", "meta_ads_collector",
        "-q", keyword,
        "-c", country,
        "-s", "active",
        "-n", str(max_ads),
        "--delay", str(delay),
        "-o", str(out_file),
    ]
    log(f"Collecting ads for '{keyword}' ...")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        log(f"  MetaAdsCollector failed (exit {result.returncode}). Last lines:")
        for line in (result.stderr or result.stdout).strip().splitlines()[-5:]:
            log(f"    {line}")
        return []
    if not out_file.exists():
        log("  No output file. An empty result does not prove there are no ads.")
        return []
    ads = [json.loads(line) for line in out_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    log(f"  {len(ads)} ads saved to {out_file.name}")
    return ads


# ---------------------------------------------------------------- step 2: group by page

def days_since(iso_text: str | None) -> int:
    if not iso_text:
        return 0
    try:
        start = datetime.fromisoformat(iso_text.replace("Z", "+00:00"))
    except ValueError:
        return 0
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    return max(0, (datetime.now(timezone.utc) - start).days)


def has_message_signal(creative: dict) -> bool:
    cta = (creative.get("cta_type") or "").upper()
    if "MESSAGE" in cta or "WHATSAPP" in cta:
        return True
    link = (creative.get("link_url") or "").lower()
    if any(part in link for part in MESSAGE_LINK_PARTS):
        return True
    text = " ".join(
        str(creative.get(k) or "") for k in ("body", "title", "description", "cta_text")
    ).lower()
    return any(word in text for word in MESSAGE_WORDS)


def group_by_page(ads: list[dict]) -> dict[str, dict]:
    """Group ads by page. Each ad carries "_keyword": the search that found it."""
    pages: dict[str, dict] = {}
    for ad in ads:
        keyword = ad.get("_keyword")
        page = ad.get("page") or {}
        page_id = str(page.get("id") or "").strip()
        if not page_id:
            continue
        entry = pages.setdefault(page_id, {
            "page_id": page_id,
            "page_name": page.get("name"),
            "page_url": page.get("page_url") or f"https://www.facebook.com/{page_id}",
            "category": page.get("category"),
            "likes": page.get("likes"),
            "active_ads": 0,
            "max_running_days": 0,
            "message_cta": False,
            "ad_texts": [],
            "keyword": keyword,
        })
        if ad.get("is_active") is not False:
            entry["active_ads"] += 1
        entry["max_running_days"] = max(entry["max_running_days"], days_since(ad.get("delivery_start_time")))
        for creative in ad.get("creatives") or []:
            if has_message_signal(creative):
                entry["message_cta"] = True
            body = (creative.get("body") or "").strip()
            if body and body not in entry["ad_texts"] and len(entry["ad_texts"]) < 3:
                entry["ad_texts"].append(body[:600])
    return pages


# ---------------------------------------------------------------- step 4 and 5: page details

def normalise_bd_phone(raw: str | None) -> str | None:
    """Return a valid Bangladeshi number in E.164 form (+8801XXXXXXXXX), or None."""
    if not raw:
        return None
    try:
        number = phonenumbers.parse(raw, "BD")
    except phonenumbers.NumberParseException:
        return None
    if number.country_code != 880 or not phonenumbers.is_valid_number(number):
        return None
    e164 = phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
    return e164 if re.fullmatch(r"\+8801[3-9]\d{8}", e164) else None


def parse_count(value) -> int | None:
    """Turn '12K', '1.2M' or '3,456' into an integer."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().upper().replace(",", "")
    match = re.match(r"([\d.]+)\s*([KM]?)", text)
    if not match:
        return None
    number = float(match.group(1))
    return int(number * {"": 1, "K": 1_000, "M": 1_000_000}[match.group(2)])


def page_details(page_url: str) -> dict:
    try:
        info = FacebookPageScraper.PageInfo(page_url) or {}
    except Exception as exc:  # the scraper raises on network or layout changes
        log(f"  Page details failed for {page_url}: {exc}")
        return {}
    return info


# ---------------------------------------------------------------- step 6: send

def send_to_n8n(url: str, token: str, lead: dict) -> bool:
    data = json.dumps(lead, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, method="POST",
        headers={"Content-Type": "application/json", "X-Lead-Token": token},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return 200 <= response.status < 300
    except urllib.error.URLError as exc:
        log(f"  Could not reach n8n ({exc}). Check N8N_WEBHOOK_URL and that the workflow is active.")
        return False


# ---------------------------------------------------------------- main

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="Print leads instead of sending them")
    args = parser.parse_args()

    env = load_env(HERE / ".env")
    webhook_url = env.get("N8N_WEBHOOK_URL", "http://localhost:5678/webhook/fb-leads")
    token = env.get("LEAD_TOKEN", "")
    country = env.get("COUNTRY", "BD")
    max_ads = int(env.get("MAX_ADS_PER_KEYWORD", "100"))
    ad_delay = float(env.get("AD_REQUEST_DELAY", "3"))
    page_delay_min = float(env.get("PAGE_DELAY_MIN", "6"))
    page_delay_max = float(env.get("PAGE_DELAY_MAX", "12"))
    max_pages = int(env.get("MAX_PAGES_PER_RUN", "150"))
    resend_after_days = int(env.get("RESEND_AFTER_DAYS", "30"))

    if not args.dry_run and not token:
        sys.exit("LEAD_TOKEN is missing in collector/.env")

    keywords_file = HERE / "keywords.txt"
    keywords = [
        k.strip() for k in keywords_file.read_text(encoding="utf-8").splitlines()
        if k.strip() and not k.startswith("#")
    ]
    if not keywords:
        sys.exit("keywords.txt has no keywords")

    state = open_state()
    sent = skipped = failed = 0

    # Collect every keyword first and remove duplicate ads (the same ad can match
    # several keywords), so each page is counted and sent only once per run.
    all_ads: dict[str, dict] = {}
    for keyword in keywords:
        for ad in collect_ads(keyword, country, max_ads, ad_delay):
            ad_key = str(ad.get("id") or ad.get("ad_archive_id") or id(ad))
            if ad_key not in all_ads:
                ad["_keyword"] = keyword
                all_ads[ad_key] = ad
    pages = group_by_page(list(all_ads.values()))
    log(f"{len(all_ads)} unique ads from {len(pages)} unique pages")

    for page in pages.values():
        if sent >= max_pages:
            log(f"Reached MAX_PAGES_PER_RUN ({max_pages}). Stopping for today.")
            return
        if recently_sent(state, page["page_id"], resend_after_days):
            skipped += 1
            continue

        details = page_details(page["page_url"])
        lead = {
            "page_id": page["page_id"],
            "page_name": details.get("page_name") or page["page_name"],
            "page_url": details.get("page_url") or page["page_url"],
            "category": details.get("page_category") or page["category"],
            "followers": parse_count(details.get("page_followers")) or parse_count(page["likes"]),
            "phone": normalise_bd_phone(details.get("page_phone")),
            "email": (details.get("page_email") or None),
            "website": (details.get("page_website") or None),
            "active_ads": page["active_ads"],
            "max_running_days": page["max_running_days"],
            "message_cta": page["message_cta"],
            "sample_ad_text": "\n---\n".join(page["ad_texts"]),
            "intro": details.get("page_intro") or details.get("page_about"),
            "keyword": page["keyword"],
            "details_found": bool(details),
        }

        if args.dry_run:
            print(json.dumps(lead, ensure_ascii=False, indent=2))
            sent += 1
        elif send_to_n8n(webhook_url, token, lead):
            mark_sent(state, page["page_id"])
            sent += 1
            log(f"  Sent: {lead['page_name']}")
        else:
            failed += 1
            if failed >= 3:
                sys.exit("Stopped after 3 failed sends. Check n8n and LEAD_TOKEN.")

        time.sleep(random.uniform(page_delay_min, page_delay_max))

    log(f"Done. Sent {sent}, skipped (already sent) {skipped}, failed {failed}.")


if __name__ == "__main__":
    main()
