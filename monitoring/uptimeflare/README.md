# UptimeFlare

External checks run by [UptimeFlare](https://github.com/lyc8503/UptimeFlare) on Cloudflare Workers (free plan). Use the latest release (it fixes CVE-2026-29779).

## Monitors

| Monitor | Type | Target | Interval | Alert after |
| --- | --- | --- | --- | --- |
| `rock-01` | HTTP | `https://charmlab.<domain>/health` with header `X-Charmlab-Token: <health-token>` | 1 min | 5 min |
| Each exposed service | HTTP | Its public URL | 1 min | 3 min |

## Notifications

Webhook to `https://charmlab.<domain>/alerts` with `Authorization: Bearer <alerts-token>` and a JSON body following [docs/status-api.md](../../docs/status-api.md#post-alerts):

| Event | `level` | `title` | `source` |
| --- | --- | --- | --- |
| Monitor down | `critical` | `<monitor> down` | `uptimeflare` |
| Monitor back | `resolved` | `<monitor> back` | `uptimeflare` |

The webhook template syntax and header support depend on the UptimeFlare release: follow its wiki. Keep tokens in Worker secrets, not in `uptime.config.ts`.

## Status page

`status.<domain>`, password protected.
