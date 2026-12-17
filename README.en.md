# DD Monitor

[繁體中文](README.md) | [日本語](README.ja.md) | **English**

A clean way to view Eventernote. It shows the events you plan to attend and upcoming events by the voice actors and artists you follow, all on one page. Enter an Eventernote ID to start, or create an account to sync across devices.

    Phone ─HTTPS:8443→ Tailscale Funnel → 127.0.0.1:8070 → container ─shared cache / queue→ Eventernote
                                                             └ ./data (accounts, lists, cache)

The interface is available in Traditional Chinese, Japanese and English. It follows your browser's language, and you can switch at the top right.

## Deployment

You need Docker (with Compose) and Tailscale with Funnel enabled.

    cp .env.example .env   # then set DD_PUBLIC_URL to your own URL

    mkdir -p data && sudo chown 1000:1000 data   # the container writes data as UID 1000
    docker compose up -d
    sudo tailscale funnel --bg --https=8443 8070
    docker compose exec dd-monitor python server.py link admin   # prints a link for setting the admin password

- Regular users: open the page and enter an Eventernote ID to use it as a guest. You can create an account later and keep your list.
- Invited accounts (optional): these have a request allowance separate from the public one. Log in as admin, then go to "Settings & follows" → "Create invite link".
- If a user forgets their password: click "Reset password" in the same place and send them the link.
- If the admin password is lost: run the `link admin` command above again.
- Update to a new version: `git pull && docker compose pull && docker compose up -d`
- Run your own modified code: `docker compose up -d --build`
- View logs: `docker compose logs -f`
- Stop public access: `sudo tailscale funnel --https=8443 off`. Don't use `reset`, because it also turns off Funnel for your other services.
- Back up: `data/dd.sqlite3`. `data/config.json` is left over from the old single-user version and is only imported on first start.

## Rate limits

| Applies to | Limit | Set in |
|---|---|---|
| Requests to Eventernote | 1 per second and 5,000 per day across the whole site | `eventernote.py` |
| Cache | Shared by everyone for 3 hours. "Refresh" doesn't refetch data less than 10 minutes old. Favorites are cached for 1 minute and update right away when you press "Refresh" | `eventernote.py` |
| Eventernote requests per user | 150 in a burst, then 1 every 10 seconds. Up to 4 waiting at once (30 site-wide) | `eventernote.py` |
| Eventernote returns 403, 429 or 503, or keeps failing | Requests pause automatically, for longer after each failure (up to 1 hour). Old data is shown meanwhile | `eventernote.py` |
| Guests and self-registered accounts combined | 300 in a burst, then 1 every 43 seconds (about 2,000 per day). Up to 20 waiting at once | `eventernote.py` |
| Guests | Eventernote requests are counted per IP. Each IP can create 10 guests, then 1 every 10 minutes. Guests are deleted after 90 days without a visit | `server.py`, `store.py` |
| Each IP | 300 requests in a burst, then 4 per second. 10 login attempts, then 1 per minute | `server.py` |
| Each account | 200 requests in a burst, then 2 per second. Up to 100 follows | `server.py` |
| Whole site | 64 connections; 30 invited accounts, 200 self-registered accounts and 2,000 guests; 1 CPU and 256 MB for the container | `server.py`, `compose.yaml` |

Counts are kept in memory and reset on restart. If Eventernote changes its layout and data can no longer be read, update the parsing rules in `eventernote.py`.

## Translations

All interface text and error messages are in `static/i18n.js`. Each entry lists Traditional Chinese, Japanese and English, in that order. The server only returns error codes, which map to the `e_<code>` entries.

## Development and releases

Commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/). Run `npm install` once (requires Node.js 26.13 or later), and every commit will be checked automatically. When you push to `main`, semantic-release runs in GitHub Actions, picks the version number, and creates a tag and a GitHub Release. Each new version also builds a Docker image (amd64 and arm64) and pushes it to `ghcr.io/l-law1iet/dd-monitor`, with tags such as `latest`, `1`, `1.1` and `1.1.0`.

| Commit | Release |
|---|---|
| `fix: ...` | Patch (1.0.0 → 1.0.1) |
| `feat: ...` | Minor (1.0.0 → 1.1.0) |
| `feat!: ...` / `BREAKING CHANGE:` | Major (1.0.0 → 2.0.0) |
| `docs:` `chore:` `ci:` `refactor:` `test:` … | None |

## License

[MIT](LICENSE)
