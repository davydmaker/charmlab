// @ts-check
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import cspInlineHashes from "./integrations/csp-inline-hashes.mjs";

// Set by the GitHub Pages workflow; the defaults serve the site from the root for local work.
const site = process.env.SITE_URL ?? "http://localhost:4321";
const base = process.env.BASE_PATH ?? "/";
const repo = process.env.REPO_URL ?? "https://github.com/davydmaker/charmlab";
const ogImage = new URL(`${base.replace(/\/$/, "")}/og.png`, site).href;

export default defineConfig({
  site,
  base,
  security: {
    csp: {
      directives: [
        "default-src 'self'",
        "img-src 'self' data: blob:",
        "connect-src 'self'",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "upgrade-insecure-requests",
      ],
      // Pagefind (search) compiles WebAssembly.
      scriptDirective: { resources: ["'self'", "'wasm-unsafe-eval'"] },
      // Starlight and its icons use style attributes.
      styleDirective: { resources: ["'self'", "'unsafe-inline'"] },
    },
  },
  integrations: [
    starlight({
      title: "charmlab",
      description: "A small, always-on home server in a 3D-printed 5\" mini rack.",
      logo: { src: "./src/assets/logo.svg" },
      head: [
        { tag: "meta", attrs: { property: "og:image", content: ogImage } },
        { tag: "meta", attrs: { property: "og:image:width", content: "1280" } },
        { tag: "meta", attrs: { property: "og:image:height", content: "640" } },
        { tag: "meta", attrs: { property: "og:image:alt", content: "The charmlab rack, black with red top rails, next to the project name" } },
        { tag: "meta", attrs: { name: "twitter:image", content: ogImage } },
        { tag: "meta", attrs: { name: "theme-color", content: "#c62828" } },
      ],
      social: [{ icon: "github", label: "GitHub", href: repo }],
      editLink: { baseUrl: `${repo}/edit/main/site/` },
      customCss: ["./src/styles/custom.css", "./src/styles/diagrams.css"],
      sidebar: [
        { label: "Overview", link: "/" },
        {
          label: "Rack",
          items: [
            { label: "3D viewer", slug: "rack/viewer" },
            { label: "Printed parts", slug: "rack/parts" },
            { label: "Shopping list", slug: "rack/shopping-list" },
          ],
        },
        { label: "Guides", items: [{ autogenerate: { directory: "guides" } }] },
      ],
    }),
    cspInlineHashes(),
  ],
});
