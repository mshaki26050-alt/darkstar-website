import json, os, urllib.parse, urllib.request
from datetime import date, timedelta, datetime, timezone
from pathlib import Path

BASE = "https://api3.adsterratools.com/publisher"
TOKEN = os.environ.get("ADSTERRA_API_TOKEN", "").strip()
DOMAIN_ID = os.environ.get("ADSTERRA_DOMAIN_ID", "6335164").strip()
OUT = Path("revenue")
OUT.mkdir(exist_ok=True)

def fetch(path, params):
    url = BASE + path + "?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"X-API-Key": TOKEN, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

if not TOKEN:
    raise SystemExit("ADSTERRA_API_TOKEN GitHub Actions secret is missing; no fabricated earnings written.")

end = date.today() - timedelta(days=1)
start = end - timedelta(days=29)
payload = fetch("/stats.json", {
    "domain": DOMAIN_ID,
    "start_date": start.isoformat(),
    "finish_date": end.isoformat(),
    "group_by[]": ["date"]
})
(OUT / "adsterra-stats.json").write_text(json.dumps({
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "provider": "Adsterra",
    "domain_id": DOMAIN_ID,
    "period": {"start": start.isoformat(), "end": end.isoformat()},
    "source": "official Adsterra Publisher API",
    "data": payload
}, indent=2) + "\n", encoding="utf-8")
print("Imported official Adsterra statistics for", start, "through", end)
