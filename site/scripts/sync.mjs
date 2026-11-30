// Copies the guides from ../docs and the rack parts from ../hardware into the site, so the repository keeps one copy of each.
// Runs before `astro dev` and `astro build`.
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, posix } from "node:path";
import { fileURLToPath } from "node:url";

const site = dirname(dirname(fileURLToPath(import.meta.url)));
const root = dirname(site);
const base = (process.env.BASE_PATH ?? "/").replace(/\/?$/, "/");
const repo = process.env.REPO_URL ?? "https://github.com/davydmaker/charmlab";

/** Rewrites Markdown links; `map` returns the new target or undefined to keep it, and `text` may rename the link. */
const links = (md, map, text = (t) => t) => md.replace(/\[([^\]]*)\]\(([^)\s]+)\)/g, (all, label, target) => {
  const out = map(target);
  return out === undefined ? all : `[${text(label)}](${out})`;
});

const external = (t) => /^[a-z]+:/i.test(t) || t.startsWith("#");

/** Splits the first `# Title` line from the body. */
function splitTitle(md) {
  const m = md.match(/^# (.+)\n+/);
  if (!m) throw new Error("missing # title");
  return [m[1].trim(), md.slice(m[0].length)];
}

const frontmatter = (fields) =>
  "---\n" + Object.entries(fields).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join("\n") + "\n---\n\n";

// Guides: order and descriptions come from the table in docs/README.md
const docs = join(root, "docs");
const guidesOut = join(site, "src/content/docs/guides");
rmSync(guidesOut, { recursive: true, force: true });
mkdirSync(guidesOut, { recursive: true });
const index = readFileSync(join(docs, "README.md"), "utf8");
const rows = [...index.matchAll(/^\| \[([\w-]+)\.md\]\([\w-]+\.md\) \| (.+) \|$/gm)].map((m) => ({ name: m[1], description: m[2] }));
if (!rows.length) throw new Error("no guides found in docs/README.md");

const guideLink = (target) => {
  if (external(target)) return undefined;
  const [path, hash] = target.split("#");
  const anchor = hash ? `#${hash}` : "";
  if (/^[\w-]+\.md$/.test(path)) {
    const name = path.replace(/\.md$/, "");
    return name === "README" ? `${base}${anchor}` : `${base}guides/${name.toLowerCase()}/${anchor}`;
  }
  // anything else in the repository opens on GitHub
  return `${repo}/blob/main/${posix.normalize(posix.join("docs", path))}${anchor}`;
};

// Mermaid blocks render on GitHub. On the site, a block right after <!-- site-diagram: <name> --> becomes src/diagrams/<name>.html.
const diagrams = (md, file) => {
  const out = md.replace(/<!-- site-diagram: ([\w-]+) -->\n```mermaid\n[\s\S]*?\n```/g, (all, name) =>
    readFileSync(join(site, "src/diagrams", `${name}.html`), "utf8").trim(),
  );
  if (out.includes("```mermaid")) throw new Error(`${file}: Mermaid block without a <!-- site-diagram: <name> --> line before it`);
  return out;
};

const guides = rows.map((r) => ({ ...r, md: splitTitle(readFileSync(join(docs, `${r.name}.md`), "utf8")) }));
const titles = new Map(guides.map((g) => [`${g.name}.md`, g.md[0]]));
// a link written as the file name ("setup.md") shows the guide title on the site
const guideText = (label) => titles.get(label) ?? label;

guides.forEach(({ name, description, md: [title, body] }, i) => {
  const plain = description.replace(/`([^`]+)`/g, "$1");
  writeFileSync(join(guidesOut, `${name}.md`), frontmatter({ title, description: plain, sidebar: { order: i + 1 }, editUrl: `${repo}/edit/main/docs/${name}.md` }) + links(diagrams(body, `docs/${name}.md`), guideLink, guideText));
});

// Rack parts: STL files, the assembly used by the 3D viewer and the parts page
const rack = join(root, "hardware/rack-5in");
const modelsOut = join(site, "public/models/rack-5in");
rmSync(modelsOut, { recursive: true, force: true });
mkdirSync(modelsOut, { recursive: true });
cpSync(join(rack, "stl"), join(modelsOut, "stl"), { recursive: true });
cpSync(join(rack, "assembly.json"), join(modelsOut, "assembly.json"));

const [, partsBody] = splitTitle(readFileSync(join(rack, "README.md"), "utf8"));
const partLink = (target) => {
  if (external(target)) return undefined;
  if (target.startsWith("stl/") || target === "assembly.json") return `${base}models/rack-5in/${target}`;
  return `${repo}/blob/main/${posix.normalize(posix.join("hardware/rack-5in", target))}`;
};
writeFileSync(
  join(site, "src/content/docs/rack/parts.md"),
  frontmatter({
    title: "Printed parts",
    description: "STL files of the 5\" rack: structure, modules and accessories, with quantities and print notes.",
    editUrl: `${repo}/edit/main/hardware/rack-5in/README.md`,
  }) +
    links(diagrams(partsBody, "hardware/rack-5in/README.md"), partLink),
);

console.log(`sync: ${rows.length} guides, rack parts and models`);
