 import json
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import requests

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")
ALERT_RSS_URL = os.environ.get("ALERT_RSS_URL", "")

REPORT_FILE = "reports.json"
NS = {"atom": "http://www.w3.org/2005/Atom"}


def send_telegram(message: str):
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": message},
            timeout=15,
        )
    except Exception as e:
        print(f"Telegram error: {e}")


def load_reports():
    if os.path.exists(REPORT_FILE):
        with open(REPORT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"seen_links": [], "runs": []}


def main():
    data = load_reports()
    seen = set(data.get("seen_links", []))
    found_this_run = []
    errors = []

    if not ALERT_RSS_URL:
        errors.append("ALERT_RSS_URL secret is not set in GitHub repo settings.")
    else:
        try:
            r = requests.get(ALERT_RSS_URL, timeout=20)
            if r.status_code != 200:
                errors.append(f"HTTP {r.status_code} fetching Google Alerts RSS")
            else:
                root = ET.fromstring(r.content)
                for entry in root.findall("atom:entry", NS):
                    title_el = entry.find("atom:title", NS)
                    link_el = entry.find("atom:link", NS)
                    title = title_el.text.strip() if title_el is not None and title_el.text else "Listing"
                    href = link_el.attrib.get("href", "") if link_el is not None else ""
                    if not href:
                        continue
                    is_new = href not in seen
                    found_this_run.append({"title": title, "url": href, "new": is_new})
                    if is_new:
                        seen.add(href)
                        send_telegram(f"🚨 New Bengaluru Listing!\n{title}\n{href}")
        except Exception as e:
            errors.append(f"RSS error: {e}")

    data["seen_links"] = list(seen)
    data["runs"].insert(
        0,
        {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "trigger": os.environ.get("GITHUB_EVENT_NAME", "manual"),
            "matches": found_this_run,
            "errors": errors,
        },
    )
    data["runs"] = data["runs"][:100]

    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


if __name__ == "__main__":
    main()
