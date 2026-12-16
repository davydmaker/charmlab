# AGENTS.md

Guidance for AI coding agents working on charmlab. `CLAUDE.md` is a symlink to this file. Humans should read [CONTRIBUTING.md](CONTRIBUTING.md); everything there applies to agents too.

## Project

charmlab is an always-on home server (a ROCK Pi 4B+ node) in a 3D-printed 5" mini rack, with its docs site, alerting, status display, firmware and deploy files.

| Path | What it is |
|---|---|
| `site/` | Astro Starlight docs site for GitHub Pages, with a three.js viewer of the rack |
| `workers/charmlab-alerts/` | Cloudflare Worker (TypeScript) that delivers alerts to Telegram, email and WhatsApp and checks the node and public addresses from outside |
| `node/charmlab-status/` | Python service on the node: checks, alerts, round display, `/status` and `/health` |
| `firmware/status-panel/` | ESP32-C3 firmware (PlatformIO, Arduino) for the status panel |
| `firmware/rescue-bridge/` | ESP32 firmware for the serial console dongle |
| `deploy/` | systemd, udev, Docker, SSH, firewall and backup files installed on the node |
| `docs/` | Guides, copied into the site by `site/scripts/sync.mjs` |
| `hardware/rack-5in/` | Printed parts (STL) and `assembly.json` |

## Commands

```sh
# site/
npm ci
npm run dev
npm run build

# workers/charmlab-alerts/
npm ci
npm run typecheck
npm test

# node/charmlab-status/
pip install --require-hashes --no-deps -r requirements-dev.txt
pytest
ruff check src tests
pip-audit -r requirements-dev.txt --require-hashes --disable-pip

# firmware/<project>/ (copy include/secrets.example.h to include/secrets.h first)
pio run
sh test/host/run.sh   # status-panel only
```

The Node version is pinned in `.nvmrc` and enforced by `engines`, `devEngines` and `engine-strict` in each `package.json` and `.npmrc`. Never use `--force`, `--ignore-engines`, `--ignore-scripts=false` or similar flags to get past an install error.

## Definition of done

A change is not done until the checks of the parts it touches pass: build for `site/`, typecheck and tests for the Worker, ruff and pytest for `charmlab-status`, `pio run` and the host tests for the firmware. CI (`.github/workflows/ci.yml`) runs the same checks plus `npm audit`, `npm audit signatures`, lockfile-lint and pip-audit; CodeQL, zizmor, gitleaks, vet, Scorecard and the actions lockfile check (`gh actions-lock --verify`) run in their own workflows.

## Conventions

- Code, routes, file names, configuration keys, JSON fields and identifiers are in English.
- Text shown to people (display, panel, alert messages) comes from a translation table, in English by default; Brazilian Portuguese is an option.
- Values specific to one installation (LAN subnet, user name, domain, serial numbers) are placeholders in angle brackets, such as `<domain>`.
- Edit the guides in `docs/` and the parts list in `hardware/`, never the copies under `site/src/content/docs/`.

## Dependencies

- Each `.npmrc` enforces exact versions, a 7-day release age, no install scripts and registry-only packages. Never override these settings.
- Python dev tools and PlatformIO install from `requirements-*.txt` with hashes, generated from the `.in` files with the `uv pip compile` command at the top of each file. PlatformIO `platform` and `lib_deps` use exact versions.
- Ask before adding any dependency, and pin it to an exact version.
- Dependabot pull requests for `github-actions` all change `.github/workflows/actions.lock`: merge them one at a time and comment `@dependabot rebase` on the next one before merging it.
- The Node version is pinned in `.nvmrc`, `engines.node` and `devEngines`. Bump them together.
- Workflow actions use the full version tag (`owner/repo@vX.Y.Z`) and their commits are pinned in `.github/workflows/actions.lock`. When you change a workflow, run `gh actions-lock` in the same change and commit both together. Never edit `.github/workflows/actions.lock` by hand and never use `--accept-moved`.
- Workflows keep minimal permissions, `persist-credentials: false`, a `timeout-minutes` on every job and no cache in the deploy workflow.

## Security

- Secrets never enter the repository. Every secret has an `*.example` file next to where it is used, and the real files are in `.gitignore`.
- Do not weaken the Worker checks in `workers/charmlab-alerts/src/index.ts` and `src/auth.ts`: rate limit before the token, constant-time token comparison, JSON content type, 16 KiB body limit, input validation in `src/alert.ts`, security headers on every answer.
- Do not weaken the URL checks in `node/charmlab-status/src/charmlab_status/config.py` (`https://` for the alerts endpoint, `http://` or `https://` for HTTP services) or the `--` separators in the `subprocess` calls of `readings.py`.
- Keep the CSP in `site/astro.config.mjs` and `site/integrations/csp-inline-hashes.mjs`. Do not add `'unsafe-inline'` or `'unsafe-eval'` to `script-src`.
- OTA in `firmware/status-panel` stays off by default; it is compiled only with `CHARMLAB_OTA=1` (the `status-panel-ota` and `ota` environments).

## Git

- Every change from contributors and agents reaches `main` through a pull request with the required checks green, merged with squash. Only the maintainer can push to `main` directly (ruleset bypass); agents never push to `main`.
- Commits must be signed. A pull request with an unsigned commit cannot be merged, even with squash.
- Never update a Dependabot or third-party pull request with "Update branch" or `gh pr update-branch`: the generated commit is unsigned. Comment `@dependabot rebase`, or `@dependabot recreate` when someone else changed the branch.
- User-facing changes go in `CHANGELOG.md`. In a pull request, add them to the `[Unreleased]` section. The maintainer turns each change into a version with its date: minor for something new, patch for fixes and small adjustments. Never raise the major version: the project stays in 0.x while it is being built.
- Each version has a signed tag, `v<version>`, on the commit that added it to the changelog. Tags cannot be changed or deleted after they are pushed.
