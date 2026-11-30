# Security

Thank you for helping keep charmlab safe.

## Reporting a vulnerability

**Do not open a public issue for security problems.** Use GitHub's private reporting instead:

https://github.com/davydmaker/charmlab/security/advisories/new

Please include, when possible:

- what the issue allows an attacker to do, and its impact;
- steps to reproduce, ideally on your own setup (see below);
- the version or commit you tested;
- a suggested fix, if you have one.

We aim to acknowledge reports within 7 days. A fix may take longer depending on severity. You will get updates on the report itself and, if you want, credit in the advisory published after the fix.

## Supported versions

Only the `main` branch receives fixes. That covers the docs site, the alerts Worker in `workers/charmlab-alerts`, the status service in `node/charmlab-status`, the firmware in `firmware/` and the deploy files in `deploy/`.

## How to test

Run the pieces on your own hardware and accounts: `npm run dev` and `npm test` in `workers/charmlab-alerts`, `pytest` in `node/charmlab-status`, and your own board for the firmware. Never test against someone else's node, Worker or Telegram bot.

We ask that you:

- do not access, change or delete other people's data;
- do not run high-volume automated scanners or denial-of-service attacks against the docs site or any deployed Worker;
- give us reasonable time to fix the issue before disclosing it.

Good-faith research within these rules is welcome and will not be treated as an attack.

## Out of scope

- Volumetric denial of service.
- Issues that require prior access to the victim's device, network or account.
- Missing headers or settings without a demonstrated impact.
- Social engineering and attacks on third-party infrastructure (GitHub, Cloudflare, Telegram, CallMeBot).
