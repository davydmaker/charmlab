# Status API

## GET /status

Served by `charmlab-status` on port 8080, LAN only (firewall). Read by the status panel every 10 seconds.

```json
{
  "led": { "color": "red", "mode": "fast" },
  "summary": "SSD disconnected",
  "alerts": [
    { "id": "ssd", "level": "critical", "text": "SSD disconnected", "since": 1764420000 }
  ],
  "node": { "temp_c": 48.5, "cpu": 7, "ram": 38, "emmc": 22, "ssd": null, "uptime_s": 86400 },
  "network": { "ip": "192.168.1.20", "eth_mbps": 1000 },
  "internet": { "ok": true, "latency_ms": 18 },
  "access": { "tailscale": true, "tunnel": true },
  "services": [ { "name": "web-app", "ok": false } ]
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `led.color` | `green`, `yellow`, `red`, `blue` | Color of the most severe state |
| `led.mode` | `solid`, `slow`, `fast` | Blink mode (slow: 1 Hz, fast: 4 Hz) |
| `summary` | string | Headline, already translated: the most severe problem, `Starting` while the first checks run, or `All good` |
| `alerts[].id` | string | Stable identifier of the problem (`ssd`, `docker`, `temp`, `disk-emmc`, `disk-ssd`, `tunnel`, `backup`, `internet`, `service:<name>`) |
| `alerts[].level` | `critical`, `warning` | Severity |
| `alerts[].text` | string | Text to show, already translated |
| `alerts[].since` | Unix time, seconds | When the problem started |
| `node.temp_c` | number | SoC temperature in °C |
| `node.cpu`, `node.ram` | 0 to 100 | Usage in percent |
| `node.emmc`, `node.ssd` | 0 to 100 or `null` | Disk usage in percent; `null` when not mounted |
| `node.uptime_s` | integer | Seconds since boot |
| `network.ip` | string | IPv4 address: Ethernet, or Wi-Fi when the cable has no address |
| `network.eth_mbps` | integer or `null` | Negotiated Ethernet speed; `null` without a cable |
| `internet.ok` | boolean | At least one of 1.1.1.1 and 8.8.8.8 answered |
| `internet.latency_ms` | number or `null` | Best round trip of the last check |
| `access.tailscale`, `access.tunnel` | boolean | Tailscale connected, `cloudflared` active |
| `services[]` | list | Every service in `services.toml` with its last result |

- No answer for 30 seconds: the panel shows `rock-01 not responding`, red with slow blink.
- `503`, empty body: the checks of `charmlab-status` stopped for 3 minutes, such as with a disk that hangs. The panel treats it as no answer.

## GET /health

Served by `charmlab-status` on port 8080 and published only through the tunnel as `charmlab.<domain>/health`.

| Request | Answer |
| --- | --- |
| Header `X-Charmlab-Token: <token>` correct | `200`, body `ok` |
| Header missing or wrong | `404`, empty body |
| Header correct, but the checks stopped for 3 minutes | `503`, empty body |

- The answer only says that `charmlab-status` is alive, with its checks running, and reachable from outside. Problems on the node are reported by `charmlab-status` itself.

## POST /alerts

Served by the `charmlab-alerts` Worker at `charmlab.<domain>/alerts`.

Request:

```http
POST /alerts HTTP/1.1
Host: charmlab.<domain>
Authorization: Bearer <token>
Content-Type: application/json

{ "level": "critical", "title": "SSD disconnected", "message": "rock-01, since 14:32\n\nCheck the cable of the SSD.", "source": "charmlab-status",
  "id": "rock-01:ssd", "since": 1797427177, "fields": [ { "name": "Node", "value": "rock-01" } ] }
```

| Field | Rules |
| --- | --- |
| `level` | `critical`, `warning` or `resolved` |
| `title` | 1 to 120 characters |
| `message` | 1 to 2000 characters. The text after the first blank line is what to do; Telegram shows commands between backticks as code |
| `fields` | Optional, up to 8 facts of one line: `name` up to 32 characters, `value` up to 120. Telegram shows the values under the title, instead of the first part of `message` |
| `id` | Optional, 1 to 128 characters in one line. The same from the start of a problem to its `resolved`: Telegram keeps one numbered card for it. Without it, the alert is a message on its own |
| `since` | Optional, start of the problem in unix seconds |
| `source` | 1 to 64 characters: letters, digits, `.`, `_` and `-` |

Answers:

| Status | When | Body |
| --- | --- | --- |
| `202` | At least one channel delivered | `{ "delivered": ["telegram", "email"], "failed": [] }` |
| `400` | Invalid JSON or fields | `{ "error": "invalid_body", "details": [...] }` |
| `401` | Missing or wrong token | `{ "error": "unauthorized" }` |
| `404` | Other path | `{ "error": "not_found" }` |
| `405` | Other method on `/alerts` | `{ "error": "method_not_allowed" }` |
| `413` | `Content-Length` above 16 KiB | `{ "error": "body_too_large" }` |
| `415` | `Content-Type` other than `application/json` | `{ "error": "unsupported_media_type" }` |
| `429` | More than 30 requests per minute from the same IP | `{ "error": "rate_limited" }` |
| `502` | Every channel failed | `{ "delivered": [], "failed": [...] }` |
