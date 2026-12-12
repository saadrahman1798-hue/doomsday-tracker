# Doomsday / Dhaka: public live tracker

A free website anyone can open to see Avengers: Doomsday showtimes and seats left at every Star
Cineplex branch. GitHub refreshes the data about every 5 minutes, even when your PC is off.
Anyone can also get phone alerts through the public ntfy topic **doomsday-dhaka-q4tv5**.

| File | What it does |
|---|---|
| `index.html` | the page (reloads `data.json` every minute; `?demo` shows sample data) |
| `data.json` | latest showtimes, rewritten by the GitHub job |
| `demo.json` | made-up sample shows for previewing the page |
| `update_data.py` | fetches showtimes, writes `data.json`, sends the public phone push |
| `.github/workflows/update.yml` | runs `update_data.py` every 5 minutes |

## Put it online (GitHub Pages, free, about 5 minutes)

1. Sign in at github.com (or create a free account), then click **New repository**.
   Name it e.g. `doomsday-tracker`, set it to **Public**, and create it.
2. Click **uploading an existing file** and drag in `index.html`, `data.json`, `demo.json`,
   `update_data.py` and `README.md`. Commit.
3. **Add file → Create new file**, name it `.github/workflows/update.yml`, paste in the contents of
   that file from this folder, and commit. (Windows hides folders that start with a dot, so this is
   easier than dragging it in.)
4. **Settings → Pages**: Source = *Deploy from a branch*, Branch = `main`, folder `/ (root)`. Save.
5. **Settings → Actions → General → Workflow permissions**: choose *Read and write permissions*. Save.
6. **Actions** tab: enable workflows if asked, open *Refresh ticket data*, and click **Run workflow** once.

Your site is at `https://YOUR-USERNAME.github.io/doomsday-tracker/`. Share that link.

Notes:
- GitHub's 5-minute timer is best effort: at busy times it can run 5–15 minutes late. The page
  always shows when its data was last updated.
- `data.json` is only rewritten when something changes (or every 30 minutes as a heartbeat), so
  the repo doesn't fill up with commits.
- To change the public alert topic, edit `NTFY_PUBLIC_TOPIC` in `update.yml`.
