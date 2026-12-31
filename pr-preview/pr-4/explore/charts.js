// The charts of the page, as SVG or HTML text. A mark with `data-tip` shows it as a tooltip.

export const SERIES = ["#257de0", "#f47230", "#00b894"];

export const escape = (text) =>
  String(text).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

export function format(x) {
  if (x === null || x === undefined || Number.isNaN(x)) return "–";
  if (typeof x !== "number") return String(x);
  const size = Math.abs(x);
  if (size >= 1000) return Math.round(x).toLocaleString("en");
  if (size >= 100) return x.toFixed(0);
  if (size >= 10) return String(+x.toFixed(1));
  if (size >= 0.1 || size === 0) return String(+x.toFixed(2));
  return String(+x.toPrecision(2));
}

export const percent = (x) => (x > 0 && x < 0.001 ? "<0.1%" : `${(100 * x).toFixed(x < 0.0995 ? 1 : 0)}%`);

const clip = (text, length) => (text.length > length ? `${text.slice(0, length - 1)}…` : text);

export function legend(series) {
  return `<div class="legend">${series.map((s) => `<span><i style="background:${s.color}"></i>${escape(s.name)}</span>`).join("")}</div>`;
}

function ticks(low, high, count = 5) {
  const rough = (high - low) / count;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough);
  const found = [];
  for (let t = Math.ceil(low / step) * step; t <= high + step / 1e6; t += step) found.push(Math.abs(t) < step / 1e6 ? 0 : t);
  return found;
}

// Lines named at their right end, a dashed one for `dash`. `mark` is the x of the vehicle; `x` holds the position of
// each point.
export function lines({ x, series, label, mark, high, tickAt, tickText = format, valueText = format, ends = true, width = 640, height = 290 }) {
  const box = { left: 46, right: width - (ends ? 140 : 16), top: 12, bottom: height - 40 };
  const top = high ?? (Math.max(...series.flatMap((s) => s.values)) * 1.05 || 1);
  const px = (v) => box.left + ((v - x[0]) / (x.at(-1) - x[0])) * (box.right - box.left);
  const py = (v) => box.bottom - (Math.min(v, top) / top) * (box.bottom - box.top);
  const grid = ticks(0, top, 4).map(
    (t) => `<line x1="${box.left}" x2="${box.right}" y1="${py(t)}" y2="${py(t)}" class="grid"/><text x="${box.left - 8}" y="${py(t) + 4}" text-anchor="end">${valueText(t)}</text>`,
  );
  const axis = (tickAt ?? ticks(x[0], x.at(-1), 7)).map((t) => `<text x="${px(t)}" y="${box.bottom + 17}" text-anchor="middle">${tickText(t)}</text>`);
  const paths = series.map(
    (s) => `<path d="M${s.values.map((v, i) => `${px(x[i]).toFixed(1)},${py(v).toFixed(1)}`).join("L")}" fill="none" stroke="${s.color}" stroke-width="2" stroke-linejoin="round"${s.dash ? ' stroke-dasharray="5 4"' : ""}/>`,
  );
  // The names, moved apart where the lines end together
  const names = (ends ? series : []).map((s) => ({ ...s, y: py(s.values.at(-1)) })).sort((a, b) => a.y - b.y);
  names.forEach((n, i) => (n.y = Math.max(n.y, i ? names[i - 1].y + 15 : box.top)));
  let floor = box.bottom + 4;
  for (const n of [...names].reverse()) {
    n.y = Math.min(n.y, floor);
    floor = n.y - 15;
  }
  const labels = names.map(
    (n) => `<circle cx="${box.right + 12}" cy="${n.y}" r="4" fill="${n.color}"/><text x="${box.right + 21}" y="${n.y + 4}" class="name">${escape(clip(n.name, 19))}</text>`,
  );
  const here = mark === undefined || mark < x[0] || mark > x.at(-1) ? "" : `<line x1="${px(mark)}" x2="${px(mark)}" y1="${box.top}" y2="${box.bottom}" class="here"/>`;
  const bands = x.map((v, i) => {
    const from = i ? (px(x[i - 1]) + px(v)) / 2 : box.left;
    const to = i < x.length - 1 ? (px(v) + px(x[i + 1])) / 2 : box.right;
    const order = [...series].sort((a, b) => b.values[i] - a.values[i]);
    const tip = [`${label}: ${tickText(v)}`, ...order.map((s) => `${s.name}: ${valueText(s.values[i])}`)].join("\n");
    return `<g class="band" data-tip="${escape(tip)}"><rect x="${from}" y="${box.top}" width="${to - from}" height="${box.bottom - box.top}" class="hit"/><line x1="${px(v)}" x2="${px(v)}" y1="${box.top}" y2="${box.bottom}" class="cross"/></g>`;
  });
  return `<svg viewBox="0 0 ${width} ${height}" class="chart" role="img" aria-label="${escape(label)}">${grid.join("")}${axis.join("")}
    <line x1="${box.left}" x2="${box.right}" y1="${box.bottom}" y2="${box.bottom}" class="axis"/>${here}${paths.join("")}${labels.join("")}${bands.join("")}
    <text x="${(box.left + box.right) / 2}" y="${height - 5}" text-anchor="middle" class="title">${escape(label)}</text></svg>`;
}

// One bar of 100% for each row
export function stacked(rows, series) {
  const bars = rows.map((name, i) => {
    const parts = series.map((s) => {
      const share = s.values[i];
      const text = share > 0.07 ? percent(share) : "";
      return `<div style="flex:${share} 0 0;background:${s.color}" data-tip="${escape(`${name}\n${s.name}: ${percent(share)}`)}">${text}</div>`;
    });
    return `<div class="stack"><span>${escape(name)}</span><div class="stack-bar">${parts.join("")}</div></div>`;
  });
  return `${legend(series)}<div class="stacks">${bars.join("")}</div>`;
}

// A column for each of the whole numbers from `first`, with its share above it where there is room
export function columns(shares, { first = 0, label, tip, width = 640, height = 230 }) {
  const box = { left: 10, right: width - 10, top: 22, bottom: height - 40 };
  const step = (box.right - box.left) / shares.length;
  const most = Math.max(...shares) || 1;
  const every = Math.ceil(24 / step); // of the numbers under the columns
  const marks = shares.map((share, i) => {
    const x = box.left + i * step;
    const tall = ((box.bottom - box.top) * share) / most;
    const text = step >= 34 && share > 0 ? `<text x="${x + step / 2}" y="${box.bottom - tall - 6}" text-anchor="middle">${percent(share)}</text>` : "";
    const name = i % every ? "" : `<text x="${x + step / 2}" y="${box.bottom + 17}" text-anchor="middle">${first + i}</text>`;
    return `<g data-tip="${escape(tip(first + i, share))}"><rect x="${x}" y="${box.top}" width="${step}" height="${box.bottom - box.top}" class="hit"/>
      <rect x="${x + 1}" y="${box.bottom - tall}" width="${Math.max(1, step - 2)}" height="${tall}" rx="2" fill="${SERIES[0]}"/>${text}${name}</g>`;
  });
  return `<svg viewBox="0 0 ${width} ${height}" class="chart" role="img" aria-label="${escape(label)}">${marks.join("")}
    <line x1="${box.left}" x2="${box.right}" y1="${box.bottom}" y2="${box.bottom}" class="axis"/>
    <text x="${width / 2}" y="${height - 5}" text-anchor="middle" class="title">${escape(label)}</text></svg>`;
}

// One tooltip for the page, that follows the pointer over any mark with `data-tip`
export function startTooltips() {
  const box = document.body.appendChild(Object.assign(document.createElement("div"), { className: "explore-tooltip", hidden: true }));
  document.addEventListener("pointermove", (event) => {
    const mark = event.target.closest?.("[data-tip]");
    box.hidden = !mark?.dataset.tip;
    if (box.hidden) return;
    if (box.textContent !== mark.dataset.tip) box.textContent = mark.dataset.tip;
    const x = Math.min(event.clientX + 14, innerWidth - box.offsetWidth - 8);
    const below = event.clientY + 16 + box.offsetHeight < innerHeight;
    box.style.transform = `translate(${x}px,${below ? event.clientY + 16 : event.clientY - box.offsetHeight - 10}px)`;
  });
}
