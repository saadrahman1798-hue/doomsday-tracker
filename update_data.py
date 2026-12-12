"""
Refreshes data.json for the public tracker page and alerts people when new shows go on sale:
  - phone push via a public ntfy topic per movie
  - email via Buttondown, only to subscribers who ticked that movie (needs BUTTONDOWN_API_KEY)

Run by GitHub Actions every few minutes; also works locally:  python update_data.py
"""

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://api.kichole.com"
ORG_ID = "0ab00001-0000-0000-0000-000000000001"
SITE_URL = os.environ.get("SITE_URL", "https://saadrahman1798-hue.github.io/doomsday-tracker/")
BD_KEY = os.environ.get("BUTTONDOWN_API_KEY", "").strip()
BD_USER = os.environ.get("BUTTONDOWN_USERNAME", "").strip()
OUT = Path(__file__).resolve().parent / os.environ.get("OUT_FILE", "data.json")
BD = timezone(timedelta(hours=6))
EMAIL_GAP = timedelta(hours=2)  # at most one email per movie per 2 hours; later shows roll into the next one

MOVIES = [
    {"key": "doomsday", "slug": "avengers-doomsday", "topic": "doomsday-dhaka-q4tv5", "tag": "doomsday"},
    {"key": "dune", "slug": "dune-part-three", "topic": "dune-dhaka-ip2c7", "tag": "dune"},
]


def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0 (ticket tracker)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def push(topic, title, body, click=None):
    headers = {"Title": title, "Priority": "high", "Tags": "tickets"}
    if click:
        headers["Click"] = click
    urllib.request.urlopen(
        urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"), headers=headers), timeout=15
    )


def buttondown(method, path, payload=None, extra_headers=None):
    headers = {"Authorization": f"Token {BD_KEY}", "Content-Type": "application/json"}
    headers.update(extra_headers or {})
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(f"https://api.buttondown.com/v1{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
        try:
            return json.loads(raw or "{}")
        except ValueError:
            return {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Buttondown {method} {path}: {e.code} {e.read().decode('utf-8', 'ignore')[:300]}")


def tag_id(name):
    """Create the tag if needed (upsert) and return its id."""
    color = {"doomsday": "#e8382f", "dune": "#d98a2b"}.get(name, "#888888")
    res = buttondown("POST", "/tags", {"name": name, "color": color}, {"X-Buttondown-Collision-Behavior": "overwrite"})
    return res["id"]


def fmt_time(t):
    h, m = map(int, t.split(":"))
    return f"{h % 12 or 12}:{m:02d} {'PM' if h >= 12 else 'AM'}"


def email_body(title, shows, page_url):
    lines = [f"New **{title}** shows just went on sale at Star Cineplex:", ""]
    by_day = {}
    for s in shows:
        by_day.setdefault(s["date"], {}).setdefault(s["branch"].split(",")[0], []).append(s)
    shown = 0
    for day in sorted(by_day):
        d = datetime.strptime(day, "%Y-%m-%d").strftime("%A %d %B")
        lines.append(f"**{d}**")
        for branch, ss in sorted(by_day[day].items()):
            times = ", ".join(f"{fmt_time(s['time'])} ({s['format']})" for s in sorted(ss, key=lambda x: x["time"]))
            lines.append(f"- {branch}: {times}")
            shown += 1
            if shown >= 20:
                break
        lines.append("")
        if shown >= 20:
            lines.append("…and more.")
            break
    lines += [
        f"See every showtime and seats left: {page_url}",
        "",
        "Book on the official site: https://starcineplex.com",
        "",
        "Popular shows sell fast, so book soon.",
        "",
        "_You're getting this because you signed up for ticket alerts on the unofficial Dhaka ticket tracker. "
        "It isn't affiliated with Star Cineplex._",
    ]
    return "\n".join(lines)


def send_email(movie_cfg, title, shows):
    tid = tag_id(movie_cfg["tag"])
    page_url = f"{SITE_URL}#{movie_cfg['key']}"
    branches = sorted({s["branch"].split(",")[0] for s in shows})
    where = branches[0] if len(branches) == 1 else f"{len(branches)} branches"
    payload = {
        "subject": f"{title} tickets on sale at Star Cineplex ({where})",
        "body": email_body(title, shows, page_url),
        "status": "about_to_send",
        "filters": {
            "filters": [{"field": "subscriber.tags", "operator": "contains", "value": tid}],
            "groups": [],
            "predicate": "and",
        },
    }
    # Buttondown asks for this header to confirm that an API-created email should really go out
    buttondown("POST", "/emails", payload, {"X-Buttondown-Live-Dangerously": "true"})


def collect(movie, venues, now):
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
    return shows


def main():
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    old_state = old.get("state", {})
    first_run = not old_state
    catalog = {m["slug"]: m for m in get(f"/catalog/api/movies?listing=active&orgId={ORG_ID}")}
    venues = {v["id"]: v for v in get("/catalog/api/venues")}
    now = datetime.now(BD)
    movies_out, state = [], {}

    if BD_KEY and not old.get("emailReady"):
        # one-time check that the Buttondown key works (creates the tags; sends nothing)
        try:
            for cfg in MOVIES:
                print("buttondown tag ok:", cfg["tag"], tag_id(cfg["tag"]))
            old["emailReady"] = True
        except Exception as e:
            print("buttondown check failed:", e)

    for cfg in MOVIES:
        movie = catalog.get(cfg["slug"])
        st = dict(old_state.get(cfg["key"], {}))
        st.setdefault("pushedIds", [])
        st.setdefault("emailedIds", [])
        if not movie:
            state[cfg["key"]] = st
            continue
        title = movie["title"]["en"]
        shows = collect(movie, venues, now)
        selling = [s for s in shows if s["status"] == "Selling"]

        # phone push: right away for every new batch
        pushed = set(st["pushedIds"])
        new_push = [s for s in selling if s["id"] not in pushed]
        if new_push and not first_run:
            try:
                branches = sorted({s["branch"].split(",")[0] for s in new_push})
                push(cfg["topic"], f"{title} tickets on sale ({len(new_push)} new show{'s' * (len(new_push) > 1)})",
                     "Branches: " + ", ".join(branches) + "\nBook at starcineplex.com", click=new_push[0]["url"])
            except Exception as e:
                print("push failed:", e)
        st["pushedIds"] = sorted(pushed | {s["id"] for s in selling})

        # email: batched, at most one per EMAIL_GAP per movie
        emailed = set(st["emailedIds"])
        new_mail = [s for s in selling if s["id"] not in emailed]
        last = datetime.fromisoformat(st["lastEmailAt"]) if st.get("lastEmailAt") else None
        if new_mail and first_run:
            emailed |= {s["id"] for s in new_mail}  # baseline on first run, don't email old shows
        elif new_mail and BD_KEY and (last is None or now - last >= EMAIL_GAP):
            try:
                send_email(cfg, title, new_mail)
                emailed |= {s["id"] for s in new_mail}
                st["lastEmailAt"] = now.isoformat(timespec="seconds")
                print(f"emailed {cfg['tag']} subscribers about {len(new_mail)} shows")
            except Exception as e:
                # wait the full gap before retrying, so a send that half-worked can't turn into duplicates
                st["lastEmailAt"] = now.isoformat(timespec="seconds")
                print("email failed (will retry after the gap):", e)
        st["emailedIds"] = sorted(emailed)
        state[cfg["key"]] = st

        movies_out.append(
            {
                "key": cfg["key"],
                "slug": cfg["slug"],
                "title": title,
                "release": movie.get("localReleaseDate") or movie.get("releaseDate"),
                "runtime": movie.get("duration"),
                "formats": movie.get("formats"),
                "url": f"https://starcineplex.com/movies/{cfg['slug']}",
                "publicTopic": cfg["topic"],
                "emailTag": cfg["tag"],
                "shows": shows,
            }
        )

    data = {"updated": now.isoformat(timespec="seconds"), "buttondownUser": BD_USER,
            "emailReady": bool(old.get("emailReady")), "movies": movies_out, "state": state}
    same = {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in data.items() if k != "updated"}
    if same and old and now - datetime.fromisoformat(old["updated"]) < timedelta(minutes=30):
        print("no change")
        return
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", ", ".join(f"{m['key']}: {len(m['shows'])} shows" for m in movies_out))


if __name__ == "__main__":
    main()
