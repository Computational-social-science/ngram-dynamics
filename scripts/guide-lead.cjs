"use strict";

// Shared drawing for the opening figure and the script-free Markdown preview.
// The two observations are the endpoints. The animated guide is not data.
const escape = value => String(value).replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[c]);

function getPlot(model) {
  const { story, terms, rows } = model;
  const ends = story.period.map(year => rows.find(row => row.year === year));
  if (ends.some(row => !row)) throw new Error("Missing opening observation");
  const levels = ends.map(row => row.values.map(value => Number(value) * 1e6));
  const leader = levels.map(pair => Number(pair[0] < pair[1]));
  if (levels.some(pair => !pair.every(v => Number.isFinite(v) && v > 0) || pair[0] === pair[1])) {
    throw new Error("The two illustrated observations must have strict positive ranks");
  }
  // Match the tables. Two decimals would hide the small Italian decline in 1979.
  const digits = ["de", "fr", "it"].includes(model.lang) ? 3 : 2;
  const fmt = n => n.toLocaleString(model.lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const values = terms.map((word, i) => levels.map((pair, t) => ({
    rank: leader[t] === i ? 1 : 2, fraction: fmt(pair[i]),
    y: story.max ? +(166 - 136 * pair[i] / story.max).toFixed(3) : leader[t] === i ? 55 : 136,
  })));
  if (values.flat().some(p => p.y < 30 || p.y > 166)) throw new Error("Value outside the chosen scale");
  if (!story.max && leader[0] === leader[1]) throw new Error("The recorded rank exchange was not found");
  const axes = story.max ? [[30, story.max], [98, story.max / 2], [166, 0]] : [[55, 1], [136, 2]];
  const leaders = leader.map(i => `‘${terms[i]}’`);
  const description = story.period.map((year, t) =>
    `${year} · ${terms.map((word,i) => `‘${word}’ #${values[i][t].rank} · ${values[i][t].fraction}`).join(" / ")}`
  ).join(". ") + ` (${story.unit}). ${story.scope}`;
  return { axes, values, leaders, description };
}

function geometry(model, plot) {
  const tracks = model.terms.map((word, i) => {
    const [a, b] = plot.values[i];
    const d = `M117 ${a.y}C225 ${a.y} 301 ${b.y} 409 ${b.y}`;
    const key = `curve-${i}`;
    const markers = [a,b].map(({rank,y}, j) => {
      const style = `rank-endpoint${rank === 1 ? " is-leader" : ""}`;
      const x = j === 0 ? 117 : 409;
      return i ? `<path class="${style} rank-diamond" d="M${x} ${y}m0 -8 8 8-8 8-8-8Z"/>`
        : `<circle class="${style}" cx="${x}" cy="${y}" r="6"/>`;
    });
    const motion = `style="offset-path:path('${d}')"`;
    return `<g class="rank-track${i ? " secondary" : ""}" data-series="${i}">
      <defs><path id="${key}" pathLength="100" d="${d}"/></defs>
      <use class="rank-line" href="#${key}"/>
      <use class="rank-trail rank-halo" href="#${key}" aria-hidden="true"/>
      <use class="rank-trail rank-streak" href="#${key}" aria-hidden="true"/>
      ${markers.join("")}
      ${i ? `<path class="replay-marker rank-diamond" ${motion} d="M0 -9 9 0 0 9-9 0Z" aria-hidden="true"/>`
          : `<circle class="replay-marker" ${motion} r="7.5" aria-hidden="true"/>`}
      <use class="rank-hit" href="#${key}" aria-hidden="true"/>
    </g>`;
  });
  return `<path class="rank-guide" d="M78 166V30H449V166Z M78 98H449"/>
    <path class="rank-guide rank-endpoints" d="M117 30V166 M409 30V166"/>
    <path class="rank-year-highlight at-start" d="M117 30V166"/>
    <path class="rank-year-highlight at-end" d="M409 30V166"/>
    <g class="rank-axes">
      ${plot.axes.map(([y,value]) => `<text x="62" y="${y+7}" text-anchor="end">${value}</text>`).join("")}
      ${model.story.period.map((y, t) => `<text x="${t ? 409 : 117}" y="202" text-anchor="middle">${y}</text>`).join("")}
    </g>
    ${tracks.join("\n")}`;
}

function lead(model) {
  const { story, terms } = model;
  const plot = getPlot(model);
  const keys = terms.map((term,i) => {
    const data = plot.values[i].map(({rank,fraction}) => `#${rank} · ${fraction}`);
    return `<li><button type="button" class="legend-key" data-series="${i}" aria-pressed="false" data-first="${data[0]}" data-last="${data[1]}" data-label="${escape(`‘${term}’ · ${story.unit}`)}"><i class="${i ? "legend-diamond" : "legend-dot"}" aria-hidden="true"></i><bdi>‘${escape(term)}’</bdi></button></li>`;
  });
  return `<figure class="lead-figure" aria-labelledby="lead-plot-caption" data-idle>
    <figcaption id="lead-plot-caption">
      <div class="lead-caption-bar"><span class="kicker">Google Books · ${escape(story.name)}</span>
        <button type="button" id="lead-replay" data-play="${story.resume}" data-pause="${story.pause}" hidden>${story.pause}</button>
      </div>
      <strong>${escape(story.example)}</strong>
    </figcaption>
    <svg class="lead-chart guide-plot" dir="ltr" viewBox="0 0 476 220" role="img" aria-labelledby="lead-chart-title lead-chart-desc">
      <title id="lead-chart-title">${escape(story.example)} · ${story.period.join("–")}</title>
      <desc id="lead-chart-desc">${escape(plot.description)}</desc>
      ${geometry(model, plot)}
    </svg>
    <ul class="lead-legend" dir="ltr">${keys.join("")}</ul>
    <div id="lead-reading" class="lead-reading">
      <span class="reading-label">${escape(story.leader)}</span>
      ${story.period.map((y,t) => `<span class="reading-year" dir="ltr">${y} <strong><bdi>${escape(plot.leaders[t])}</bdi></strong></span>`).join("")}
    </div>
    <p class="lead-scope">${escape(story.scope)}</p>
    <div class="lead-foot"><a href="#evidence">${story.method}</a><a href="data/${model.csv}" download>CSV ↓</a></div>
  </figure>`;
}

function preview(model, motion, brand) {
  const { story, terms } = model;
  const plot = getPlot(model);
  const rtl = model.lang === "he";
  const titleX = rtl ? 471 : 37;
  const textDir = rtl ? 'direction="rtl"' : "";
  const titleSize = ({fr:39,de:40,ru:43,"zh-CN":51,it:47,es:51,he:46})[model.lang];
  const logo = brand.match(/<svg[^>]*>([\s\S]*?)<\/svg>/)[1];
  return `<svg xmlns="http://www.w3.org/2000/svg" xml:lang="${model.lang}" width="1040" height="358" viewBox="0 0 1040 358" role="img" aria-labelledby="title description">
<title id="title">${escape(story.headline.join(" "))}</title>
<desc id="description">${escape(plot.description)}</desc>
<defs>
  <radialGradient id="sky" cx="80%" cy="49%" r="70%"><stop stop-color="#162c47"/><stop offset="1" stop-color="#060b14"/></radialGradient>
  <linearGradient id="ink"><stop stop-color="#75afff"/><stop offset="1" stop-color="#58ebcd"/></linearGradient>
  <linearGradient id="panel" x1="0" x2="0.65" y1="0" y2="1"><stop stop-color="#152539"/><stop offset="1" stop-color="#101d2d"/></linearGradient>
</defs>
<style>
  text {font-family:Arial,Helvetica,'Microsoft YaHei','Noto Sans Hebrew',sans-serif;fill:#f1f7ff}
  .rank-guide {fill:none;stroke:#3a5069;stroke-width:1}
  .rank-endpoints {stroke-dasharray:4 5}
  .rank-year-highlight {stroke:#b8dffe;stroke-width:1.7;opacity:0}
  .rank-axes text {font-size:22px;fill:#bfcee3;font-weight:600}
  .rank-track {color:#75afff;fill:currentColor}
  .rank-track.secondary {color:#58ebcd}
  .secondary .rank-line {stroke-dasharray:3 2.4}
  .rank-line {fill:none;stroke:currentColor;stroke-width:3;stroke-linecap:round}
  .rank-diamond {stroke:currentColor;stroke-width:1}
  .rank-trail,.replay-marker {opacity:0}
  .rank-trail {fill:none;stroke:currentColor;stroke-linecap:round}
  .rank-halo {stroke-width:13;filter:blur(5px)}
  .rank-streak {stroke-width:3.8;stroke:#def8ff}
  .replay-marker {stroke:#e5fbff;stroke-width:1;filter:drop-shadow(0 0 7px currentColor)}
  .rank-hit {display:none}
  .compact-key {display:none}
  @media (max-width:560px) {
    .full-key {display:none}
    .compact-key {display:block}
    .preview-plot {transform:translate(363px,13px) scale(1.435)}
    .rank-axes text {font-size:30px}
  }
${motion ? "  " + motion : ""}
</style>
<rect width="1040" height="358" rx="16" fill="url(#sky)"/>
<g class="full-key">
<g transform="translate(38 36) scale(.86)" fill="none">${logo}</g>
<text x="91" y="57" style="font-size:25px;font-weight:700;letter-spacing:-.8px">Ngram Dynamics</text>
<text x="${titleX}" y="115" ${textDir} style="font-size:18px;fill:#b7cbee;font-weight:600">Google Books · ${escape(story.name)} · <tspan direction="ltr" unicode-bidi="embed">${story.period.join("–")}</tspan></text>
<g style="font-size:${titleSize}px;font-weight:700;letter-spacing:${model.lang === "zh-CN" ? 0 : -1.4}px" ${textDir}>
  <text x="${titleX}" y="183">${escape(story.headline[0])}</text>
  <text x="${titleX}" y="241" style="fill:url(#ink)">${escape(story.headline[1])}</text>
</g>
<text x="${titleX}" y="307" ${textDir} style="fill:#becfe3;font-size:22px">${escape(story.example)}</text>
<rect x="504" y="24" width="510" height="310" rx="17" fill="url(#panel)" stroke="#38516c"/>
<g font-size="23" font-weight="600">
  <circle cx="554" cy="290" r="6" fill="#75afff"/>
  <text x="573" y="298">${escape(`‘${terms[0]}’`)}</text>
  <path d="M790 282l8 8-8 8-8-8Z" fill="#58ebcd"/>
  <text x="809" y="298">${escape(`‘${terms[1]}’`)}</text>
</g>
</g>
<g class="compact-key">
  <g transform="translate(31 52) scale(1.03)" fill="none">${logo}</g>
  <text x="96" y="79" style="font-size:36px;fill:#b7cbee;font-weight:600">${story.max ? "Viewer ×10⁶" : "Google Books"}</text>
  <circle cx="48" cy="164" r="11" fill="#75afff"/>
  <path d="M48 235l14 14-14 14-14-14Z" fill="#58ebcd"/>
  <g font-weight="600" font-size="${model.lang === "ru" ? 42 : 47}">
    <text x="80" y="178">${escape(`‘${terms[0]}’`)}</text>
    <text x="80" y="263">${escape(`‘${terms[1]}’`)}</text>
  </g>
</g>
<g transform="translate(514 34)" class="guide-plot preview-plot">${geometry(model,plot)}</g>
</svg>
`;
}

module.exports = { escape, lead, preview, getPlot };
