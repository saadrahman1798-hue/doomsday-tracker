# Ticket Watch / Dhaka: public live tracker

A free website anyone can open to see **Avengers: Doomsday** and **Dune: Part Three** showtimes and
seats left at every Star Cineplex branch. GitHub refreshes the data about every 5 minutes, even
when your PC is off.

Live at https://saadrahman1798-hue.github.io/doomsday-tracker/
(Dune tab: `…/doomsday-tracker/#dune`; sample data: `…/doomsday-tracker/?demo`).

## Alerts

| | Doomsday | Dune |
|---|---|---|
| Phone (ntfy app) | `doomsday-dhaka-q4tv5` | `dune-dhaka-ip2c7` |
| Email (Buttondown) | one list for both movies | (same) |

- **Phone:** sent straight away for every batch of new shows.
- **Email:** people sign up on the page and get alerts for both movies (choosing one movie would need
  Buttondown tags, which are on the paid plan). Buttondown sends a confirmation email first, and
  only confirmed addresses get alerts. Each movie gets at most one
  email every 2 hours, so a trickle of new shows becomes one email, not ten.

## Files

| File | What it does |
|---|---|
| `index.html` | the page: one tab per movie, reloads `data.json` every minute |
| `data.json` | latest showtimes and alert bookkeeping, rewritten by the GitHub job |
| `demo.json` | made-up sample shows for previewing (`?demo`) |
| `update_data.py` | fetches showtimes, writes `data.json`, sends phone + email alerts |
| `.github/workflows/update.yml` | runs `update_data.py` every 5 minutes |

## Email setup (Buttondown)

1. Create a free account at buttondown.com (free up to 100 subscribers).
2. In Buttondown settings, keep **double opt-in** (subscriber confirmation) switched on, and set a
   clear newsletter name and sender name, e.g. "Dhaka Ticket Watch".
3. Create an API key at https://buttondown.com/keys.
4. In a terminal in this folder (it asks for the key; paste it, it isn't shown):
   ```
   gh secret set BUTTONDOWN_API_KEY
   gh variable set BUTTONDOWN_USERNAME --body YOUR-BUTTONDOWN-USERNAME
   ```
5. Run the workflow once (`gh workflow run update.yml`). The sign-up box on the page switches on.

## Adding another movie

Add a line to `MOVIES` in `update_data.py` (key, Star Cineplex slug, a new ntfy topic, an email tag).
The page picks it up automatically as a new tab.
