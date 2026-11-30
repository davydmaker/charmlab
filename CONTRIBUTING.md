# Contributing to charmlab

Thanks for wanting to help. Bug reports, ideas, printed-part fixes and code are all welcome.

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Before you start

- **Questions:** use [Discussions](https://github.com/davydmaker/charmlab/discussions). See [SUPPORT.md](SUPPORT.md).
- **Bugs and ideas:** open an issue using one of the templates. For anything larger than a small fix, open an issue first so we can agree on the approach before you write code.
- **Security issues:** never open a public issue. Follow [SECURITY.md](SECURITY.md).

## Setup

The Node projects require the Node version in [.nvmrc](.nvmrc) (26.13.1) and npm 11.20 or newer. The Python service runs on Python 3.11 or newer; CI uses 3.13. The firmware builds with the PlatformIO version in [firmware/requirements-ci.txt](firmware/requirements-ci.txt).

| Part | Folder | Commands |
| --- | --- | --- |
| Docs site | `site/` | `npm ci`, `npm run dev`, `npm run build` |
| Alerts Worker | `workers/charmlab-alerts/` | `npm ci`, `npm run typecheck`, `npm test` |
| Status service | `node/charmlab-status/` | `pip install --require-hashes --no-deps -r requirements-dev.txt`, `pytest`, `ruff check src tests` |
| Firmware | `firmware/<project>/` | `cp include/secrets.example.h include/secrets.h`, `pio run` |
| Panel logic | `firmware/status-panel/` | `sh test/host/run.sh` |

Before opening a pull request, make sure the checks of the parts you changed pass. CI runs the same checks, plus `npm audit`, `npm audit signatures`, lockfile-lint, pip-audit, CodeQL, zizmor, gitleaks, vet, Scorecard and `gh actions-lock --verify`. If you change a workflow, run `gh actions-lock` and commit the updated `.github/workflows/actions.lock` with it.

## Dependencies

The `.npmrc` in each Node project pins exact versions, only installs releases at least 7 days old, never runs dependency install scripts and only accepts registry packages. Python dev tools and PlatformIO install from requirements files with hashes, and PlatformIO libraries are pinned to exact versions. Do not bypass these settings. A new dependency needs a reason in the pull request.

## Secrets

Never commit Wi-Fi passwords, tokens or keys. Copy the `*.example` files (`secrets.example.h`, `.dev.vars.example`, `secrets.env.example`, `*.example.toml`) and fill in the copies, which git ignores.

## Commits and pull requests

Every change reaches `main` through a pull request with the CI checks green and is merged with squash. Commits must be signed (SSH or GPG) and show as Verified on GitHub; see [GitHub's guide](https://docs.github.com/en/authentication/managing-commit-signature-verification). Add user-facing changes to the `[Unreleased]` section of [CHANGELOG.md](CHANGELOG.md).

In the pull request, describe what changed and why, link the issue and add tests for behavior changes. For printed parts, include a render or photo.

## License

The code is licensed under the [MIT License](LICENSE). The 3D models in `hardware/rack-5in/` have their own [license](hardware/rack-5in/LICENSE). By contributing, you agree that your contribution is licensed under the same terms.
