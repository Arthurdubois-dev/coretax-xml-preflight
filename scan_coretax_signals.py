import json
import urllib.request
import urllib.parse
import csv
from datetime import datetime, timezone

GH_API = "https://" + "api." + "github.com" + "/search/issues"

QUERIES = [
    "coretax xml",
    "efaktur coretax",
    "erpnext indonesia localization",
    "odoo coretax",
    "nitku npwp 16"
]

def search_github_issues(query):
    encoded = urllib.parse.quote(query)
    url = f"{GH_API}?q={encoded}&sort=updated&order=desc&per_page=10"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Coretax-Compliance-Radar/1.0",
            "Accept": "application/vnd.github.v3+json"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8")).get("items", [])
    except Exception as e:
        print(f"[WARN] Query '{query}' failed: {e}")
        return []

def main():
    seen = set()
    rows = []
    for q in QUERIES:
        items = search_github_issues(q)
        for item in items:
            html_url = item.get("html_url")
            if html_url in seen:
                continue
            seen.add(html_url)
            rows.append({
                "captured_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "query": q,
                "state": item.get("state"),
                "title": item.get("title", "").replace("\n", " "),
                "author": item.get("user", {}).get("login"),
                "updated_at": item.get("updated_at"),
                "url": html_url
            })

    out_csv = r"C:\scouting\coretax-capture-test\live_coretax_signals.csv"
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["captured_utc", "query", "state", "title", "author", "updated_at", "url"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[OK] Captured {len(rows)} live GitHub Coretax / ERPNext / Odoo Indonesia pain signals -> {out_csv}")
    for r in rows[:10]:
        print(f" - [{r['state'].upper()}] {r['title']} ({r['url']})")

if __name__ == "__main__":
    main()
