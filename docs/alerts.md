# Alerts

## Layers

| Layer | Runs on | Covers |
| --- | --- | --- |
| `charmlab-status` | `rock-01`, on the eMMC | SSD, temperature, disk usage, Docker, tunnel, local services, late backup, internet back |
| [Outside watch](#outside-watch) | Cloudflare Workers, in `charmlab-alerts` | `rock-01` unreachable (off, frozen, no internet or tunnel down) and every public address |
| `charmlab-alerts` | Cloudflare Workers | Delivery to Telegram, email and WhatsApp |
| Status panel (ESP32-C3) | Status panel | `rock-01` not answering on the LAN |

Each problem has a single source, so it is reported once.

## Channels

| Level | Telegram | Email | WhatsApp |
| --- | --- | --- | --- |
| `critical` | Yes | Yes | Yes |
| `warning` | Yes | Yes | No |
| `resolved` | Yes | No | No |

| Channel | Setup |
| --- | --- |
| Telegram | Bot created with `@BotFather`; bot token and chat ID |
| Email | Cloudflare Email Routing on `<domain>` with the destination address verified; sent through the Worker's `send_email` binding |
| WhatsApp | CallMeBot (free, personal use, only to your own number): send "I allow callmebot to send me messages" to the bot number and keep the API key |

### Telegram

Each problem is one incident, with a number:

1. When it starts, a card with a red or yellow circle, what to do and a button that copies the command.
2. While it goes on, the same card is updated, and a reply reminds you every 6 hours or when it gets worse.
3. When it ends, the same card turns green, with how long it lasted and, below, what happened and when. A silent reply says so, because Telegram does not notify when a message is edited.

In the chat, what is still red or yellow is still open. Times follow the time zone of the phone. `language` in [monitors.json](../workers/charmlab-alerts/README.md#outside-watch) is also the language of the labels on the cards.

## Problems

| Problem | Detected by | Level | Panel LED | Panel text (`en`) |
| --- | --- | --- | --- | --- |
| SSD disconnected or `/srv` missing | `charmlab-status` | `critical` | Red, fast blink | `SSD disconnected` |
| Docker stopped | `charmlab-status` | `critical` | Red, solid | `Docker stopped` |
| Temperature above 80 °C | `charmlab-status` | `critical` | Red, fast blink | `Temperature 82 °C` |
| Temperature above 70 °C for 10 minutes | `charmlab-status` | `warning` | Yellow, slow blink | `Temperature 74 °C` |
| eMMC or SSD above 80% | `charmlab-status` | `warning` | Yellow, solid | `eMMC 85%` |
| Local service down | `charmlab-status` | `critical` | Yellow, solid | `<service> down` |
| Public address down | Outside watch | `critical` | Yellow, solid | `<service> down` |
| Tunnel down | `charmlab-status` | `warning` | Yellow, solid | `Tunnel down` |
| No successful backup for 26 hours | `charmlab-status` | `warning` | Yellow, solid | `Backup late` |
| Internet down | `charmlab-status` and panel | Reported by the outside watch as `rock-01` unreachable | Red, solid | `No internet` |
| `rock-01` unreachable from outside for 5 minutes | Outside watch | `critical` | | |
| `rock-01` not answering on the LAN for 30 seconds | Panel | | Red, slow blink | `rock-01 not responding` |
| Starting or updating | `charmlab-status` | | Blue, slow blink | `Starting` |
| All good | | | Green, solid | Rack summary |

- Slow blink: once per second. Fast blink: four times per second.
- Several problems: the LED shows the most severe one and the panel cycles through all texts every 3 seconds.
- Panel button: a short press shows the next problem; holding it for 2 seconds acknowledges (the LED stops blinking and stays solid until a new problem appears); holding it for 5 seconds turns the panel screen and the rack light off or on, while the LED keeps showing the state.
- Each alert says since when and what to do about it.
- Each problem alerts once when it starts and once when it ends (`resolved`), with its duration. A problem that persists alerts again every 6 hours.
- Without internet, `charmlab-status` queues the alerts. When the connection is back, problems still going on are sent as usual, and those that started and ended in the meantime go out as one summary.
- After the node turns on, `charmlab-status` shows `Starting` until the SSD, Docker and the tunnel are up and the clock is right, for up to 3 minutes. Only then something that is not running is a problem.
- Docker and the tunnel count as stopped in the second failed check in a row, 30 seconds apart, so restarting them is not a problem.
- Open problems survive a restart of the node: they are not sent again, and their end is still sent.
- Services marked `exposed = true` are shown on the panel but only the outside watch alerts for them.
- Panel texts and alert messages come from a translation table. English is the default; `language = "pt-BR"` in the `charmlab-status` configuration and `kLang` in the panel firmware select Brazilian Portuguese.

## Health address

1. In the [tunnel](setup.md#10-remote-access), hostname `charmlab.<domain>` with the path `^/health$`, pointing to `http://127.0.0.1:8080`. Everything else is answered with `http_status:404`, so `/status` stays inside the LAN.
2. If the DNS already has a placeholder record for `charmlab` (`AAAA`, `100::`), delete it before adding the hostname, so the tunnel can create its own.
3. `charmlab-status` answers `/health` with 200 only when the `X-Charmlab-Token` header matches; otherwise 404. Contract in [status-api.md](status-api.md).

## charmlab-alerts Worker

- Address: `charmlab-alerts.<account>.workers.dev`, or `charmlab.<domain>` on your own domain, where the route `/alerts` runs before the tunnel. `POST /alerts` with `Authorization: Bearer <token>`. Contract in [status-api.md](status-api.md#post-alerts).
- Code and deployment: [workers/charmlab-alerts/](../workers/charmlab-alerts/).

## Outside watch

The `charmlab-alerts` Worker checks the addresses in `monitors.json` from Cloudflare, once a minute, and sends its own alerts. It needs no other service and fits in the free plan.

| Monitor | Good answer | Alert after |
| --- | --- | --- |
| `rock-01`, `https://charmlab.<domain>/health` with the health token | 200 | 5 min |
| Each exposed service, its public URL | Any below 400 | 3 min |

The alert about the node says what the answer means:

| Answer | Meaning |
| --- | --- |
| None, or HTTP 530 | The node is off, frozen or without internet |
| HTTP 502 or 503 | The node is online, but `charmlab-status` does not answer or its checks stopped |
| HTTP 404 | The health token or the path of the tunnel is wrong |

Setup: [workers/charmlab-alerts](../workers/charmlab-alerts/README.md#outside-watch). If Cloudflare itself is down, no alert goes out.
