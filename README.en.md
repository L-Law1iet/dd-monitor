# DD Monitor

[繁體中文](README.md) | [日本語](README.ja.md) | **English**

A clean way to view [Eventernote](https://www.eventernote.com/). See the events you're going to and upcoming events by the voice actors and artists you follow, all on one page. Host it yourself and share it with friends.

## Features

- **Four tabs**: My events, Following, Attended and Stats each have their own page. The URL keeps the current tab (`#mine`, `#feed`, `#history`, `#stats`).
- **My events**: upcoming events you registered for on Eventernote, with a countdown, door and start times, and the venue. Filter by year or month. The next one is shown as a large card at the top.
- **Events by artists you follow**: one timeline for everyone you follow. Filter by artist, year, month, region or keyword. Events you're attending and same-day clashes are marked. Artist chips are sorted by event count and hide artists with nothing to show; with many artists, the searchable "All artists" menu finds one fast. Long lists load more as you scroll.
- **Event details**: tap any event card to open a details panel (a sheet from the bottom on phones) with the full title, times, venue address, every performer (artists you follow are highlighted) and your ticket, plus one-tap buttons for map directions, copying the event info and opening Eventernote.
- **Region filter**: events are sorted by venue into Kanto, Kansai, Tokai, Kyushu & Okinawa, elsewhere in Japan, Taiwan, overseas, online and other. The server slowly looks up venue addresses on Eventernote in the background (at least 1 second apart, with a daily cap, and paused while anyone is waiting for data). Until a venue's address is known, its region is guessed from the venue and event names.
- **Favorites sync**: your follow list mirrors your Eventernote favorites. Add or remove artists on Eventernote and the change shows up here automatically.
- **Attended events**: the events you've attended, with a bar chart of events per month (per year when showing all time); click a bar to filter. It shows this year by default, and you can switch to all time, a year, or a month.
- **Stats**: totals for events, venues and ticket spending, plus rankings of how often you've seen each artist you follow, your top 10 venues, and ticket spending by artist. Filter by year or month.
- **Ticket records**: once logged in to an account, record the seat type, seat, price and notes for events in My events and Attended. The Stats page shows the ticket total and spending by artist, and you can download everything as CSV.
- **No sign-up**: enter an Eventernote ID to start. Create an account or sign in with Google later if you want to use it on other devices.
- **View another ID**: enter a friend's Eventernote ID in "Settings" to see their events, their favorite artists' events and their attended history for a while. Your own ID, follows and ticket records stay as they are. Recently viewed IDs are one tap away.
- **Share your stats**: the button at the top of Stats makes a 1080×1920 portrait recap (sized for stories) with events attended, venues, your top artists and top venue. Choose whether to show ticket spending and your Eventernote ID; phones can share it directly, and anything can download the PNG.
- **Add to Home Screen**: install it as an app (Chrome on Android: "Install app"; Safari on iPhone: "Add to Home Screen") and it opens full screen. Nothing is cached, so it always shows fresh data.
- **Light and dark themes**: the button at the top right switches between light, dark and matching your system, which is the default.
- **Accent colour**: in Settings, pick one of 10 accent colours (violet, rose, pink, orange, amber, emerald, cyan, sky, blue, silver) for the whole site, in both light and dark mode; the share card uses it too. The choice is remembered on this device.
- **Three languages**: Traditional Chinese, Japanese and English. It follows your browser's language, and you can switch manually.

Data comes from Eventernote's public pages, so no Eventernote password is needed. This site is view-only: register for events on Eventernote.

## Architecture

    Browser ─HTTPS→ reverse proxy (e.g. Tailscale Funnel) → 127.0.0.1:8070 → container ─shared cache / queue→ Eventernote
                                                                          └ ./data (accounts, lists, cache, settings)

The server is FastAPI, run by Uvicorn as a single process (rate limits and the Eventernote queue live in memory), and data is stored in SQLite (WAL mode). The front end has no build step and no npm packages.

To run it without Docker:

```sh
pip install -r requirements.txt
python server.py                         # http://127.0.0.1:8070
pip install -r requirements-dev.txt      # only for the tests
python -m unittest discover tests
```

## Installation

You need Docker (with Compose) and a reverse proxy that provides HTTPS. This example uses [Tailscale Funnel](https://tailscale.com/kb/1223/funnel).

```sh
git clone https://github.com/L-Law1iet/dd-monitor.git
cd dd-monitor
cp .env.example .env                          # set DD_PUBLIC_URL to your public URL
mkdir -p data && sudo chown 1000:1000 data    # the container writes data as UID 1000
docker compose up -d
sudo tailscale funnel --bg --https=8443 8070
docker compose exec dd-monitor python server.py link admin   # prints a link for setting the admin password
```

Open the link, set a password, and log in as `admin`.

### Google sign-in (optional)

Without this, the Google button doesn't appear and everything else works as usual.

1. In the [Google Cloud Console](https://console.cloud.google.com/), create a project and open "Google Auth Platform".
2. Under "Branding", enter an app name and support email. Under "Audience", choose "External" and click "Publish app" to move it to production. It only uses the `openid` and `email` scopes needed for sign-in, so Google doesn't need to verify it. While it stays in "Testing", only the test users you add can sign in.
3. Under "Clients", click "Create client", choose "Web application", and add `DD_PUBLIC_URL` + `/auth/google/callback` as an authorized redirect URI, for example `https://your-machine.your-tailnet.ts.net:8443/auth/google/callback`.
4. Put the client ID and secret in `.env` as `DD_GOOGLE_CLIENT_ID` and `DD_GOOGLE_CLIENT_SECRET`, then run `docker compose up -d`.

This site only receives the Google account's ID and email address, and the email is shown only in that person's own settings.

## Day-to-day tasks

| Task | Command or steps |
|---|---|
| Update to the latest version | `git pull && docker compose pull && docker compose up -d` |
| Run your own modified code | `docker compose up -d --build` |
| View logs | `docker compose logs -f` |
| Invite a friend | Log in as admin → "Settings" → "Create invite link" |
| A user forgot their password | Click "Reset password" in the same place and send them the link |
| The admin password is lost | `docker compose exec dd-monitor python server.py link admin` |
| Back up | Copy `data/dd.sqlite3`, which holds accounts, lists and ticket records. `data/cache/` doesn't need backing up |
| Stop public access | `sudo tailscale funnel --https=8443 off`. Don't use `reset`, which also turns off Funnel for your other services |

## Accounts

| Type | How it's created | Notes |
|---|---|---|
| Guest | Enter an Eventernote ID | Works only on that device. Deleted after a long time without a visit |
| Self-registered | A guest clicks "Create account" | Keeps the existing list and can log in on several devices |
| Google | Click "Sign in with Google" | Counts toward the self-registered limit. A guest who signs in with Google keeps their list; existing accounts can link Google in "Settings" |
| Invited | The admin's invite link | Has a request allowance separate from guests and self-registered accounts, so it isn't affected when strangers use theirs up |
| Admin | Created on first start | Can invite people, reset passwords, delete accounts and view request counts |

Guests can't record tickets. Log in with any kind of account to use it.

In "Settings" you can set or change your password (accounts made with Google can add one and then log in with their username and password), switch to another Google account, or unlink Google. An account without a password must set one before unlinking. Changing the password logs out your other devices.

## Rate limit settings

All rate limits are in [`config.default.toml`](config.default.toml), with a description for each. Don't edit that file. Instead, put only the settings you want to change in `data/config.toml`. For example:

```toml
[eventernote]
daily_max = 2000                            # at most 2,000 Eventernote requests a day

[requests]
per_ip = { burst = 100, every = 0.5 }       # 100 requests in a row per IP, then 1 every 0.5 seconds
```

Then run `docker compose restart`. If a name is misspelled or a value is invalid, the server refuses to start and logs the reason. Check it with `docker compose logs`.

| Section | Controls |
|---|---|
| `[eventernote]` | Requests to Eventernote: spacing, daily limit, queue limits, and allowances per user and for guests |
| `[cache]` | How long the shared cache lasts, and how new data must be for "Refresh" to skip refetching it |
| `[requests]` | Requests to this site: connections, rates per IP and per account, and login and guest-creation attempts |
| `[venues]` | Background venue lookups: how many venues a day at most, and how many days to wait after a failure |
| `[accounts]` | Limits on each account type, the follow limit, how long guests are kept, and ticket records per account |

These protections are fixed and aren't in the config file:

- If Eventernote returns 403, 429 or 503, or keeps failing, requests pause automatically, for longer after each failure (up to 1 hour). Old data is shown meanwhile.
- Counts are kept in memory and reset on restart.
- CPU and memory limits for the container are in `compose.yaml`.

## Troubleshooting

- **Eventernote data can't be read**: Eventernote may have changed its layout. Update the parsing rules in `eventernote.py`.
- **A change to your Eventernote favorites doesn't show up**: press "Refresh". When you just open the page, it can take up to a minute.

## Translations

All interface text and error messages are in [`static/i18n.js`](static/i18n.js). Each entry lists Traditional Chinese, Japanese and English, in that order. The server only returns error codes, which map to the `e_<code>` entries.

## Development and releases

Commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/). Run `npm install` once (requires Node.js 26.13 or later), and every commit will be checked automatically.

Run the tests with `python -m unittest discover tests`.

When you push to `main`, GitHub Actions checks commit messages and syntax and runs the tests. semantic-release then picks the version number and creates a tag and a GitHub Release. Each new version also builds a Docker image (amd64 and arm64) and pushes it to `ghcr.io/l-law1iet/dd-monitor`, with tags such as `latest`, `1`, `1.3` and `1.3.0`.

| Commit | Version change |
|---|---|
| `fix: ...` | 1.0.0 → 1.0.1 |
| `feat: ...` | 1.0.0 → 1.1.0 |
| `feat!: ...` or `BREAKING CHANGE:` in the body | 1.0.0 → 2.0.0 |
| `docs:`, `chore:`, `ci:`, `refactor:`, `test:` and so on | No release |

## License

[MIT](LICENSE)
