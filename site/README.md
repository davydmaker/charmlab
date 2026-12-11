# charmlab docs site

Astro Starlight site published on GitHub Pages: the guides from [docs/](../docs/), the printed parts from [hardware/rack-5in/](../hardware/rack-5in/), a shopping list and a 3D viewer of the rack.

## Content

| Source | Page |
| --- | --- |
| `../docs/*.md` | Guides, copied by `scripts/sync.mjs` before every build; order and descriptions come from the table in `docs/README.md` |
| `../hardware/rack-5in/README.md` | Printed parts, copied the same way |
| `../hardware/rack-5in/stl/` and `assembly.json` | Downloads and the 3D viewer, copied to `public/models/rack-5in/` |
| `src/content/docs/index.mdx` | Home page |
| `src/content/docs/rack/viewer.mdx` | 3D viewer (`src/components/RackViewer.astro`) |
| `src/content/docs/rack/shopping-list.md` | Shopping list |

Edit the guides and the parts list in `docs/` and `hardware/`, not the copies.

Diagrams in the guides are Mermaid blocks, which GitHub renders. The site shows an HTML and CSS version instead: put `<!-- site-diagram: <name> -->` on the line before the Mermaid block and write `src/diagrams/<name>.html` (no blank lines; classes in `src/styles/diagrams.css`). The build fails on a Mermaid block without that line.

## Commands

Requires the Node version in [.nvmrc](../.nvmrc) and npm 11.20 or newer. Run from `site/`:

| Command | Action |
| --- | --- |
| `npm ci` | Install dependencies |
| `npm run dev` | Copy the content and start the local server at `http://localhost:4321` |
| `npm run build` | Copy the content and build into `dist/` |
| `npm run preview` | Serve `dist/` |

## Publishing

`.github/workflows/docs.yml` builds and deploys the site on every push to `main` that touches `site/`, `docs/` or `hardware/`. One-time setup: in the repository settings, Pages, set Source to GitHub Actions.

The workflow sets `SITE_URL`, `BASE_PATH` and `REPO_URL` from the repository, so the site is served at `https://<user>.github.io/<repository>/`.

## Security

The build adds a Content Security Policy `<meta>` to every page (`security.csp` in `astro.config.mjs`). `integrations/csp-inline-hashes.mjs` adds the hashes of Starlight's inline scripts to it after the build. CSP does not work in `npm run dev`: check changes with `npm run build` and `npm run preview`, and look for CSP errors in the browser console. `public/.well-known/security.txt` expires on 2027-11-01: renew the `Expires` date before that.

`overrides` in `package.json` pins `css-what` to 8.1.0 (GHSA-2xp8-p559-r942, GHSA-4x64-245j-54h4, GHSA-9j36-46c5-8qff), because `svgo` 4.1.0, pulled in by Astro, still asks for `css-what` 7. Astro only runs `svgo` through `svgoOptimizer`, which this site does not use. Remove the override once `svgo` depends on `css-what` 8.1.0 or newer.

`public/og.png` (1280 x 640) is the preview image for links to the site and the repository's social preview on GitHub.

`src/assets/fonts/press-start-2p-latin-400-normal.woff2` is Press Start 2P by CodeMan38 (SIL Open Font License 1.1, `src/assets/fonts/OFL.txt`), the latin subset from `@fontsource/press-start-2p` 5.3.0. `src/styles/custom.css` uses it for the project name.
