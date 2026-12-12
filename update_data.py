"""
Refreshes data.json for the public tracker page, and sends a public phone push (ntfy)
when new shows go on sale. Run by GitHub Actions every few minutes; also works locally:

    python update_data.py
"""

import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://api.kichole.com"
ORG_ID = "0ab00001-0000-0000-0000-000000000001"
MOVIE_SLUG = os.environ.get("MOVIE_SLUG", "avengers-doomsday")
PUBLIC_TOPIC = os.environ.get("NTFY_PUBLIC_TOPIC", "")
OUT = Path(__file__).resolve().parent / os.environ.get("OUT_FILE", "data.json")
BD = timezone(timedelta(hours=6))


def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0 (ticket tracker)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def push(title, body, click=None):
    if not PUBLIC_TOPIC:
        return
    headers = {"Title": title, "Priority": "high", "Tags": "tickets"}
    if click:
        headers["Click"] = click
    req = urllib.request.Request(f"https://ntfy.sh/{PUBLIC_TOPIC}", data=body.encode("utf-8"), headers=headers)
    urllib.request.urlopen(req, timeout=15)


def main():
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    movie = next(m for m in get(f"/catalog/api/movies?listing=active&orgId={ORG_ID}") if m["slug"] == MOVIE_SLUG)
    venues = {v["id"]: v for v in get("/catalog/api/venues")}
    now = datetime.now(BD)
    shows = []
    for s in get(f"/inventory/api/shows?movieId={movie['id']}"):
        if s.get("status") == "Cancelled":
            continue
        start = datetime.strptime(f"{s['date']} {s['time']}", "%Y-%m-%d %H:%M").replace(tzinfo=BD)
        if start < now:
            continue
        v = venues.get(s["venueId"], {})
        shows.append(
            {
                "id": s["id"],
                "branch": (v.get("name") or {}).get("en", "?"),
                "branchSlug": v.get("slug", ""),
                "city": v.get("cityName", ""),
                "date": s["date"],
                "time": s["time"],
                "format": s.get("format", ""),
                "status": s.get("status", ""),
                "available": s.get("availableSeats", 0),
                "total": s.get("totalSeats", 0),
                "prices": sorted({p["price"] // 100 for p in s.get("pricing") or []}),
                "url": f"https://starcineplex.com/shows/{s['id']}/seats",
            }
        )
    shows.sort(key=lambda x: (x["date"], x["time"], x["branch"]))

    selling = [s for s in shows if s["status"] == "Selling"]
    known = set(old.get("knownSellingIds", []))
    new = [s for s in selling if s["id"] not in known]
    if new and old:  # don't fire on the very first run
        branches = sorted({s["branch"].split(",")[0] for s in new})
        try:
            push(
                f"Avengers: Doomsday tickets on sale ({len(new)} new shows)",
                "Branches: " + ", ".join(branches) + "\nBook at starcineplex.com",
                click=new[0]["url"],
            )
        except Exception as e:
            print("push failed:", e)

    data = {
        "updated": now.isoformat(timespec="seconds"),
        "movie": {
            "title": movie["title"]["en"],
            "release": movie.get("localReleaseDate") or movie.get("releaseDate"),
            "runtime": movie.get("duration"),
            "formats": movie.get("formats"),
            "url": f"https://starcineplex.com/movies/{MOVIE_SLUG}",
        },
        "publicTopic": PUBLIC_TOPIC,
        "shows": shows,
        "knownSellingIds": sorted(known | {s["id"] for s in selling}),
    }
    # only rewrite when something other than the timestamp changed, so the repo isn't spammed
    same = {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in data.items() if k != "updated"}
    if same and old:
        stamp = datetime.fromisoformat(old["updated"])
        if now - stamp < timedelta(minutes=30):
            print("no change")
            return
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(shows)} shows ({len(selling)} on sale, {len(new)} new)")


if __name__ == "__main__":
    main()
