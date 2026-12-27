"use strict";

/**
 * Build only the seven localized reading pages. The English page and README
 * are read-only inputs. Node 22+ and marked 17.0.5 are needed at build time.
 * --check compares bytes instead of writing. --package also builds/checks the
 * local offline edition with the standard-library zipfile module in Python.
 */
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { createHash } = require("node:crypto");
const { escape, lead, preview } = require("./guide-lead.cjs");
const stories = require("./guide-stories.cjs");
const explorer = require("./guide-explorer.cjs");

const root = path.resolve(__dirname, "..");
const dir = "docs/i18n/";
const text = name => fs.readFileSync(path.join(root, name), "utf8");
const homepage = text(dir + "index.html");
const repo = "https://github.com/Computational-social-science/ngram-dynamics";
const guideSite = "https://computational-social-science.github.io/ngram-dynamics/i18n/";
const motion = text(dir + "guide-motion.css");
const brand = homepage.match(/<a class="brand" [\s\S]*?<\/a>/)?.[0];
if (!brand || !homepage.includes('class="home-banner"')) throw new Error("Check the current home page template");
const keys = ["nav", "languages", "skip", "chart", "cite", "explore", "reproduce", "pause", "resume",
  "leader", "unit", "method", "comparison", "collection", "annual", "queries", "still", "reading",
  "copy", "copied", "source"];
const names = { en: "English", ...Object.fromEntries(Object.entries(stories).map(([id, story]) => [id, story.name])) };
const inputs = JSON.parse(text(dir + "data/sources.json"));
const studioNames = {
  "zh-CN": "排名工作台", fr: "Classements", de: "Rangvergleich", es: "Clasificaciones",
  it: "Classifiche", ru: "Ранги", he: "דירוגים"
};
const labNames = {
  "zh-CN": "跨语言实验室", fr: "Laboratoire des langues", de: "Sprachlabor",
  es: "Laboratorio de lenguas", it: "Laboratorio linguistico",
  ru: "Языковая лаборатория", he: "מעבדת שפות"
};

function navigation(lang, label, prefix = "") {
  const items = Object.entries(names).map(([id,name]) => {
    const attrs = `lang="${id}" dir="auto"`;
    if (id === lang) return `<span ${attrs} aria-current="page">${name}</span>`;
    const target = id === "en" ? "index.html" : `README.${id}.html`;
    return `<a ${attrs} hreflang="${id}" href="${prefix}${target}">${name}</a>`;
  });
  return `<nav class="wrap guide-navigation" aria-label="${escape(label)}">${items.join("\n")}</nav>`;
}

function readModel(lang) {
  const story = stories[lang];
  if (story.labels.length !== keys.length) throw new Error(`Check the labels for ${lang}`);
  const labels = Object.fromEntries(keys.map((key, i) => [key, story.labels[i]]));
  const witness = inputs.cases.find(item => item.language === lang);
  const { corpus, terms, year_start: start, year_end: end, csv, csv_sha256: digest } = witness;
  const source = text(dir + "data/" + csv);
  if (createHash("sha256").update(source).digest("hex") !== digest) throw new Error(`Incorrect CSV for ${lang}`);
  const [header, ...lines] = source.trimEnd().split(/\r?\n/);
  if (header !== "group,year,variant,frequency" || lines.length !== 2 * (end - start + 1)) {
    throw new Error(`Unexpected structure in ${csv}`);
  }
  const rows = Array.from({ length: end - start + 1 }, (_,i) => ({year:start+i, values:[null,null]}));
  // The guide exports have exactly four unquoted columns. Reject any other dialect.
  for (const line of lines) {
    const [group, year, term, value, extra] = line.split(",");
    const row = rows[Number(year)-start], index = terms.indexOf(term);
    if (!row || group !== corpus || index === -1 || row.values[index] !== null || extra !== undefined ||
        !/^(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(value) || !(Number(value) > 0 && Number(value) <= 1)) {
      throw new Error(`Unexpected cell in ${csv}`);
    }
    row.values[index] = value;
  }
  if (rows.some(row => row.values.includes(null))) throw new Error(`Missing cell in ${csv}`);
  return { lang, corpus, terms, rows, csv, story:{...story,...labels}, focus:story.focus, selected:story.selected };
}

function english(prefix, guidePrefix) {
  // The English reading page owns the animated header and both original case studies.
  // Keep its copy and script intact, rebasing assets for the offline entry points.
  return homepage.replace(/\b(href|src)="(?!https?:|#)([^"]+)"/g, (_, attr, target) => {
    if (target === "index.html") return attr + '="index.html"';
    const file = target.startsWith("../") ? prefix + target.slice(3) : guidePrefix + target;
    return attr + '="' + file + '"';
  }).replace(/<nav class="wrap guide-navigation"[\s\S]*?<\/nav>/,
    navigation("en", "Languages", guidePrefix));
}

function guideText(model, markedModule, md) {
  const { lang, story } = model;
  const { Marked, Renderer } = markedModule;
  const renderer = new Renderer();
  const renderLink = renderer.link, renderTable = renderer.table;
  renderer.link = function(token) {
    const html = renderLink.call(this, token);
    return /^data\/.*\.(csv|json)$/.test(token.href) ? html.replace("<a ", "<a download ") : html;
  };
  renderer.table = function(token) {
    return `<div class="table-wrap" tabindex="0" role="region" aria-label="${story.annual}">${renderTable.call(this,token)}</div>\n`;
  };
  let codeIndex = 0;
  renderer.code = function(token) {
    const id = "example-" + (++codeIndex);
    const type = token.lang === "python" ? "Python" : "CLI";
    return `<div class="guide-code"><div class="code-head"><span>${type}</span>
      <button hidden type="button" aria-controls="${id}" data-success="${story.copied}">${story.copy}</button></div>
      <pre tabindex="0" dir="ltr"><code id="${id}">${escape(token.text)}</code></pre></div>\n`;
  };
  const marked = new Marked({ gfm: true, renderer, walkTokens(token) {
    if (token.type !== "link" && token.type !== "image") return;
    if (token.type === "image" && !/^media\/[\w-]+\.svg$/.test(token.href)) throw new Error(`Unexpected image ${token.href}`);
    if (token.href === "../../README.md") token.href = "index.html";
    if (token.href.startsWith(guideSite + "english.html?")) {
      token.href = token.href.slice(guideSite.length);
    }
    if (token.href === "../../LICENSE") token.href = repo + "/blob/main/LICENSE";
    if (/^\.\.\/(?:usage-frequency|temporal-rank)\.md$/.test(token.href)) token.href = repo + "/blob/main/docs/" + token.href.slice(3);
  }});
  const heading = md.match(/^# Ngram Dynamics · (.+)$/m)?.[1];
  if (!heading) throw new Error("Guide question missing: " + lang);
  // The HTML page uses its live hero in place of the Markdown preview.
  const source = md.replace(/^<\/?div(?: dir="rtl")?>\n?/gm,"")
    .replace(/^# Ngram Dynamics · .+\n/m,"")
    .replace(/^\[English\]\(\.\.\/\.\.\/README\.md\).+\n/m,"")
    .replace(/^<a href="https:\/\/computational-social-science\.github\.io\/ngram-dynamics\/i18n\/README\.[\w-]+\.html"><picture>[\s\S]*?<\/picture><\/a>\n/m,"")
    .replace(/^\*\*\[.+\]\(README\.[\w-]+\.html\)\*\*.*\n/m,"")
    .replace(/^\[[^\]]+\]\(\.\.\/\.\.\/README\.md\)\s*$/gm,"")
    .replace(/^<details>\n<summary>.*?<\/summary>\n/gm,"")
    .replace(/^<\/details>$/gm,"").trim();
  const firstCode = source.indexOf("```");
  const reproduce = source.lastIndexOf("\n## ",firstCode);
  const cite = source.lastIndexOf("\n## ");
  if (reproduce <= 0 || cite <= reproduce || source.includes("media/lead-")) throw new Error("Unexpected reading structure for " + lang);
  const article = marked.parse(source.slice(0,reproduce))
    .replace(/<p>(<img [^>]+>)<\/p>/g,'<figure class="static-chart">$1</figure>');
  const methods = marked.parse(source.slice(reproduce,cite))
    .replace(/<p>(<img [^>]+>)<\/p>/g,'<figure class="static-chart">$1</figure>');
  const citation = marked.parse(source.slice(cite));
  if (codeIndex !== (lang === "zh-CN" ? 6 : 5)) throw new Error("Missing code block in " + lang);
  return { heading: marked.parseInline(heading), title: heading.replace(/\*/g,""), article, methods, citation };
}

function localized(model, markedModule) {
  const { lang, story:s, csv, rows, terms, corpus, focus, selected } = model;
  const content = guideText(model, markedModule, text(dir + `README.${lang}.md`));
  const direction = lang === "he" ? "rtl" : "ltr";
  const label = `${s.collection} · <bdi>${rows[0].year}–${rows.at(-1).year}</bdi>`;
  const footer = homepage.match(/<footer class="wrap"><span>([^<]*)<\/span>/)?.[1] || "Ngram Dynamics · MIT";
  return `<!doctype html>
<html lang="${lang}" dir="${direction}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${escape(content.title)} · Ngram Dynamics</title>
  <meta name="description" content="${escape(s.intro.replace(/<[^>]*>/g,""))}">
  <link rel="stylesheet" href="../explorer.css">
  <link rel="stylesheet" href="../cases.css">
  <link rel="stylesheet" href="guide.css">
  <link rel="stylesheet" href="guide-motion.css">
  <link rel="stylesheet" href="guide-explorer.css">
  <script defer src="guide-lead.js"></script>
  <script defer src="pair-values.js"></script>
  <script defer src="guide-explorer.js"></script>
</head>
<body class="guide-page">
<a class="skip" href="#main">${s.skip}</a>
<header class="home-banner">
  <nav class="wrap home-nav" aria-label="${s.nav}">
    ${brand}
    <a href="#explore">${s.chart}</a><a href="lab.html?lang=${lang}">${labNames[lang]}</a>
    <a href="studio.html?lang=${lang}&amp;ui=${lang}">${studioNames[lang]}</a><a href="#reproduce">Python &amp; CLI</a><a href="#cite">${s.cite}</a>
    <a class="repo" href="${repo}">GitHub ↗</a>
  </nav>
  ${navigation(lang,s.languages)}
  <div class="wrap home-lead">
    <div class="home-intro">
      <p class="kicker">${label}</p>
      <h1>${escape(s.headline[0])}<br><span>${escape(s.headline[1])}</span></h1>
      <p>${s.intro}</p>
      <div class="home-actions"><a class="primary" href="#explore">${s.explore} <span aria-hidden="true">↓</span></a><a href="#reproduce">${s.reproduce} <span aria-hidden="true">↓</span></a></div>
    </div>
    ${lead(model)}
  </div>
</header>
<main id="main" class="wrap">
  <header class="demo-lead">
    <div class="kicker">Google Books &nbsp; / &nbsp; ${s.comparison} &nbsp; / &nbsp; <bdi>${rows[0].year}–${rows.at(-1).year}</bdi></div>
    <h2>${content.heading}</h2>
  </header>
  ${explorer({lang,corpus,terms,rows,focus,selected})}
  <div class="guide-links"><a download href="data/${csv}">${s.annual} (CSV)</a><a href="media/pair-${lang}.svg">${s.still}</a><a download href="data/sources.json">${s.queries}</a></div>
  <article class="guide-reading" id="evidence" aria-label="${s.reading}">
    <div class="kicker">${s.reading}</div>
    ${content.article}
    <section id="reproduce">${content.methods}</section>
    <section id="cite">${content.citation}</section>
  </article>
</main>
<footer class="wrap"><span>${footer}</span><a download href="README.${lang}.md">Markdown ↓</a><a href="${repo}">${s.source} ↗</a></footer>
</body>
</html>
`;
}

function packageFiles(outputs) {
  const files = new Map(outputs);
  for (const [file, bytes] of outputs) {
    if (file.endsWith(".html")) files.set(file, Buffer.from(
      bytes.toString("utf8").replace(repo + "/blob/main/LICENSE", "../../LICENSE")));
  }
  function include(name) {
    files.set(name, fs.readFileSync(path.join(root,name)));
  }
  for (const file of ["guide.css","guide-motion.css","guide-lead.js","guide-explorer.css","guide-explorer.js",
    "studio-variants.js","topic-variants-data.js","data/topic-variants.csv",
    "studio.html","studio.css","studio.js","studio-labels.js","studio-chart.js","studio-input.js","topics-data.js","data/topics.csv",
    "season-model.js","seasons.js","seasons.html","seasons.css","seasons-data.js","data/seasons.csv",
    "pair-values.js","lab.html","lab.css","lab-model.js","lab-labels.js","lab.js","lab-data.js","lab-counts.js","review-data.js",
    "english.html","english.css","english.js","english-four.js","data/english-four.csv",
    "supplement-data.js","data/sources.json","data/english-collections.csv","media/english-ratios.svg"]) include(dir + file);
  for (const group of inputs.cases) include(dir + "counts/" + group.corpus + ".json");
  for (const name of ["proofs/language-lab/TopicVariants.lean",
    "studio.md","topic-review.csv","proofs/language-lab/RankStudio.lean","proofs/language-lab/SeasonRanks.lean",
    "seasons.md","season-review.csv","language-lab.md","language-review.md","language-review.csv","language-supplements.json",
    "edition-checks.json","proofs/language-lab/SharedEdges.lean","proofs/language-lab/lean-toolchain"]) {
    include("docs/" + name);
  }
  for (const id of Object.keys(names)) {
    include(dir + `README.${id}.md`);
    include(dir + `data/pair-${id}.csv`);
    include(dir + `media/pair-${id}.svg`);
  }
  for (const file of ["explorer.css","cases.css","observations.js","explorer.js","examples.js","observations.csv",
    "media/compare.png","case-rank.html","case-rank.csv","case-rank.js"]) include("docs/" + file);
  // The launcher uses the same version of the Viewer client as this archive.
  include("scripts/rank_studio.py");
  for (const name of ["__init__","__main__","align","cli","profiles","transport","v3","variants","viewer"]) {
    include("src/usage_frequency/" + name + ".py");
  }
  // Preserve the original site's interactive English cases for local reading.
  files.set("index.html",Buffer.from(english("docs/","docs/i18n/")));
  files.set("docs/index.html",Buffer.from(english("","i18n/")));
  const original = Buffer.from(english("../",""));
  files.set(dir + "index.html",original);
  files.set(dir + "README.en.html",original);
  return files;
}

async function main() {
  const flags = process.argv.slice(2);
  if (flags.some(flag => !["--check","--package"].includes(flag))) throw new Error("Use --check and/or --package");
  const check = flags.includes("--check");
  const marked = await import(pathToFileURL(require.resolve("marked")).href);
  const outputs = new Map();
  for (const lang of Object.keys(stories)) {
    const model = readModel(lang);
    outputs.set(dir + `README.${lang}.html`,Buffer.from(localized(model,marked)));
    const hero = preview(model,motion,brand);
    outputs.set(dir + `media/lead-${lang}.svg`,Buffer.from(hero));
    // A browser can apply the page's reduced-motion preference to <picture>
    // without exposing that preference to an SVG loaded as an image.
    outputs.set(dir + `media/lead-${lang}-still.svg`,Buffer.from(preview(model,"",brand)));
  }
  outputs.set(dir + "index.html",Buffer.from(english("../","")));
  for (const [name,bytes] of outputs) {
    const file = path.join(root,name);
    if (check) {
      if (!fs.existsSync(file) || !fs.readFileSync(file).equals(bytes)) throw new Error(`Rebuild ${name}`);
    } else if (!fs.existsSync(file) || !fs.readFileSync(file).equals(bytes)) {
      fs.writeFileSync(file,bytes);
    }
  }
  console.log(`${check ? "Verified" : "Built"} seven guides, seven animated previews and the navigation view of the English original.`);
  if (flags.includes("--package")) console.log(require("./package_guides.cjs")(root,packageFiles(outputs),{check}));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
