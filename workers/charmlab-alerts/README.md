# charmlab-alerts

Cloudflare Worker that receives alerts from `charmlab-status` and UptimeFlare and delivers them to Telegram, email (Cloudflare Email Routing) and WhatsApp (CallMeBot), according to the alert level. Contract: [docs/status-api.md](../../docs/status-api.md#post-alerts). Routing: [docs/alerts.md](../../docs/alerts.md#channels).

| Level | Telegram | Email | WhatsApp |
| --- | --- | --- | --- |
| `critical` | Yes | Yes | Yes |
| `warning` | Yes | Yes | No |
| `resolved` | Yes (silent) | No | No |

A channel without its secrets is skipped, not failed. The answer is `202` when at least one channel delivered and `502` when all of them failed.

## Layout

| Path | Content |
| --- | --- |
| `src/index.ts` | Routing, authentication and delivery fan-out |
| `src/alert.ts` | Request validation and the text shared by every channel |
| `src/auth.ts` | Bearer token check in constant time |
| `src/channels.ts` | Level routing table and the three channels |
| `test/` | Unit tests (Vitest) |

## Development

Requires the Node version in [.nvmrc](../../.nvmrc) and npm 11.20 or newer. The `.npmrc` blocks install scripts and versions published less than 7 days ago.

```bash
npm ci
npm test
npm run typecheck
cp .dev.vars.example .dev.vars   # fill in for local runs
npm run dev
```

Test locally:

```bash
curl -i http://localhost:8787/alerts \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"level":"warning","title":"Test","message":"Hello from charmlab","source":"manual"}'
```

## Deployment

```bash
npx wrangler login
npm run setup
```

`setup` asks for the address, deploys the Worker, asks for the channels you want, sets the secrets and sends a test alert. Leave a channel empty to skip it, and run it again to add one later. Nothing secret is shown on the screen.

| Channel | Before running |
| --- | --- |
| Telegram | Create a bot with [@BotFather](https://t.me/BotFather) (`/newbot`) and keep its token. The chat is found by a code that you send to the bot |
| Email | Enable Email Routing on `<domain>` and verify the destination address |
| WhatsApp | Get an API key from CallMeBot |

It also creates `ALERTS_TOKEN` and saves it in `.alerts-token`, ignored by git. Send it to the node, which deletes the file after reading it:

```bash
scp .alerts-token <user>@<rock-01-ip>:
ssh -t <user>@<rock-01-ip> 'sudo charmlab/node/charmlab-status/set-alerts.sh https://charmlab-alerts.<account>.workers.dev/alerts .alerts-token'
```

### Own address

The whole project shares one host, `charmlab.<domain>`: `/alerts` goes to this Worker and `/health` goes to the node through the tunnel. The Worker answers even when the node is off.

1. In the DNS of `<domain>`, create the proxied record that a route needs: type `AAAA`, name `charmlab`, content `100::`. Skip this step if the tunnel already created the name.
2. Run `npm run setup` and type `charmlab.<domain>` as the host. The `workers.dev` address goes off.
3. Give the new address to the node. The token stays the same:

```bash
ssh -t <user>@<rock-01-ip> 'sudo charmlab/node/charmlab-status/set-alerts.sh https://charmlab.<domain>/alerts'
```
