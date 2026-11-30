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

1. Enable Email Routing on `<domain>` and verify the destination address.
2. Set the secrets:

```bash
npx wrangler secret put ALERTS_TOKEN       # openssl rand -hex 32
npx wrangler secret put TELEGRAM_TOKEN
npx wrangler secret put TELEGRAM_CHAT_ID
npx wrangler secret put CALLMEBOT_PHONE    # with country code, such as +55...
npx wrangler secret put CALLMEBOT_KEY
npx wrangler secret put EMAIL_FROM         # alerts@<domain>
npx wrangler secret put EMAIL_TO
```

3. `npm run deploy`.
4. In the dashboard, add the custom domain `alerts.<domain>` to the Worker.
5. Send the test request above to `https://alerts.<domain>/alerts`.
