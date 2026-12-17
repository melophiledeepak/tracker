import json
import os
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")

KEYWORDS = ["legion y700", "y700 wuji", "matepad mini"]
URLS = [
    "https://www.olx.in/bengaluru_g4058803/tablets_c1455/q-legion-y700",
    "https://www.olx.in/bengaluru_g4058803/tablets_c1455/q-matepad-mini",
    "https://www.olx.in/bengaluru_g4058803/tablets_c1455/q-huawei-matepad",
]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
}
REPORT_FILE = "reports.json"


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

    for url in URLS:
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code != 200:
                errors.append(f"HTTP {r.status_code} on {url}")
                continue

            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "/item/" not in href:
                    continue
                full_url = f"https://www.olx.in{href}" if href.startswith("/") else href
                title = " ".join(a.get_text(" ", strip=True).split())
                if any(k in title.lower() for k in KEYWORDS):
                    is_new = full_url not in seen
                    found_this_run.append({"title": title, "url": full_url, "new": is_new})
                    if is_new:
                        seen.add(full_url)
                        send_telegram(f"🚨 New Bengaluru Listing!\n{title}\n{full_url}")
        except Exception as e:
            errors.append(f"{url}: {e}")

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