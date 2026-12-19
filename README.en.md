# DD Monitor

[繁體中文](README.md) | [日本語](README.ja.md) | **English**

A clean way to view [Eventernote](https://www.eventernote.com/). See the events you're going to and upcoming events by the voice actors and artists you follow, all on one page. Host it yourself and share it with friends.

## Features

- **Three tabs**: My events, Following and Attended each have their own page. The URL keeps the current tab (`#mine`, `#feed`, `#history`).
- **My events**: upcoming events you registered for on Eventernote, with a countdown, door and start times, and the venue. Filter by year or month.
- **Events by artists you follow**: one timeline for everyone you follow. Filter by artist, year, month or keyword. Events you're attending and same-day clashes are marked.
- **Favorites sync**: artists you add to or remove from your Eventernote favorites update automatically. You can also search for other artists and follow them here.
- **Attended events**: the events you've attended and how many times you've seen each artist you follow. It shows this year by default, and you can switch to all time, a year, or a month.
- **No sign-up**: enter an Eventernote ID to start. Create an account later if you want to use it on other devices.
- **Three languages**: Traditional Chinese, Japanese and English. It follows your browser's language, and you can switch manually.

Data comes from Eventernote's public pages, so no Eventernote password is needed. This site is view-only: register for events on Eventernote.

## Architecture

    Browser ─HTTPS→ reverse proxy (e.g. Tailscale Funnel) → 127.0.0.1:8070 → container ─shared cache / queue→ Eventernote
                                                                          └ ./data (accounts, lists, cache, settings)

It uses only the Python standard library and stores data in SQLite.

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

## Day-to-day tasks

| Task | Command or steps |
|---|---|
| Update to the latest version | `git pull && docker compose pull && docker compose up -d` |
| Run your own modified code | `docker compose up -d --build` |
| View logs | `docker compose logs -f` |
| Invite a friend | Log in as admin → "Settings & follows" → "Create invite link" |
| A user forgot their password | Click "Reset password" in the same place and send them the link |
| The admin password is lost | `docker compose exec dd-monitor python server.py link admin` |
| Back up | Copy `data/dd.sqlite3`. `data/cache/` doesn't need backing up |
| Stop public access | `sudo tailscale funnel --https=8443 off`. Don't use `reset`, which also turns off Funnel for your other services |

## Accounts

| Type | How it's created | Notes |
|---|---|---|
| Guest | Enter an Eventernote ID | Works only on that device. Deleted after a long time without a visit |
| Self-registered | A guest clicks "Create account" | Keeps the existing list and can log in on several devices |
| Invited | The admin's invite link | Has a request allowance separate from guests and self-registered accounts, so it isn't affected when strangers use theirs up |
| Admin | Created on first start | Can invite people, reset passwords, delete accounts and view request counts |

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
| `[accounts]` | Limits on each account type, the follow limit, and how long guests are kept |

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

When you push to `main`, GitHub Actions checks commit messages and syntax. semantic-release then picks the version number and creates a tag and a GitHub Release. Each new version also builds a Docker image (amd64 and arm64) and pushes it to `ghcr.io/l-law1iet/dd-monitor`, with tags such as `latest`, `1`, `1.3` and `1.3.0`.

| Commit | Version change |
|---|---|
| `fix: ...` | 1.0.0 → 1.0.1 |
| `feat: ...` | 1.0.0 → 1.1.0 |
| `feat!: ...` or `BREAKING CHANGE:` in the body | 1.0.0 → 2.0.0 |
| `docs:`, `chore:`, `ci:`, `refactor:`, `test:` and so on | No release |

## License

[MIT](LICENSE)
