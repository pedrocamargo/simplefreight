// The Explore page: loads Pyodide on the first click, writes the model's files into its file system and shows what
// explore.py returns, the pages in a list beside the open one. The files never leave the browser.

import { escape, format, startTooltips } from "./charts.js";
import { drawClass, drawVehicle } from "./vehicle.js";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const SKIPPED = new Set([".git", ".venv", "node_modules", "path_files"]); // folders of a dropped folder not to walk
const LARGEST_SETTINGS = 1e6; // bytes: larger YAML files aren't looked at
const DOCS = {
  settings: "../files/settings.html",
  firms: "../files/firms.html",
  households: "../files/households.html",
  persons: "../files/households.html#persons",
  zones: "../files/zones.html",
  restrictions: "../files/settings.html#bans",
  skims: "../files/skims.html",
  outputs: "../files/outputs.html",
};
const NOTES = {
  households: "Each household lives in a zone. Segments weigh households by their columns.",
  persons: "The persons of the households. Gig workers are some of them.",
  firms: "Each firm is in a zone, and has an industry and jobs.",
  skims: "The times and distances between zones, by period and vehicle class. They come from the code around the model, so this page doesn't have them.",
  outputs: "What a run writes. This page doesn't run the model.",
};

const element = (id) => document.getElementById(id);
const folder = element("explore-folder");
const example = element("explore-example");
const status = element("explore-status");
const error = element("explore-error");
const intro = element("explore-intro");
const app = element("explore-app");
const chooser = element("explore-settings");
const search = element("explore-search");
const list = element("explore-list");
const detail = element("explore-detail");

let runtime; // the promise of Pyodide and the explore module
let model; // what open_model returned of the model open
let map; // the SVG of the model's lists and decisions
let reopen; // opens another settings file of the same folder
const saved = new Map(); // the example vehicle of each segment
const closed = new Set(); // the warning boxes closed, by node

// Lets the browser show a message before Python blocks the page
const paint = () => new Promise((resolve) => setTimeout(resolve, 50));

async function fetchBytes(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.arrayBuffer();
}

async function start() {
  status.textContent = "Downloading Python…";
  const { loadPyodide } = await import(`${PYODIDE}pyodide.mjs`);
  const pyodide = await loadPyodide();
  status.textContent = "Downloading numpy, pandas and PyYAML…";
  await pyodide.loadPackage(["numpy", "pandas", "pyyaml"]);
  status.textContent = "Starting Python…";
  pyodide.unpackArchive(await fetchBytes("simplefreight_views.zip"), "zip", { extractDir: "/views" });
  pyodide.runPython("import sys; sys.path.insert(0, '/views')");
  await paint();
  const explore = pyodide.pyimport("explore");
  status.textContent = ""; // the folder dialog may be cancelled
  return { pyodide, explore };
}

function load() {
  runtime ??= start().catch((failure) => {
    runtime = undefined; // the next click tries again
    throw failure;
  });
  return runtime;
}

// Opens the model that `provide` writes into the file system, returning the path of its settings
async function openModel(provide) {
  model = undefined;
  saved.clear();
  closed.clear();
  search.value = "";
  document.body.classList.remove("explore-loaded");
  error.hidden = app.hidden = true;
  intro.hidden = false;
  history.replaceState(null, "", location.pathname);
  try {
    const python = await load();
    status.textContent = "Reading the model…";
    await paint();
    python.pyodide.runPython("import shutil; shutil.rmtree('/model', ignore_errors=True)");
    const result = JSON.parse(python.explore.open_model(await provide(python)));
    if (result.error) {
      fail("A file of the model needs fixing.", result.error);
      return;
    }
    map = (await mermaid.render("explore-diagram", result.diagram)).svg;
    model = result;
    status.textContent = "";
    intro.hidden = true;
    app.hidden = false;
    document.body.classList.add("explore-loaded"); // the page's header goes, for room
    show();
  } catch (failure) {
    fail("The model could not be opened.", failure.message);
  }
}

function fail(title, message) {
  status.textContent = "";
  error.replaceChildren(Object.assign(document.createElement("strong"), { textContent: title }));
  error.append(Object.assign(document.createElement("pre"), { textContent: message, className: "mb-0 mt-2" }));
  error.hidden = false;
}

async function write(pyodide, path, file) {
  pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
  pyodide.FS.writeFile(path, new Uint8Array(await file.arrayBuffer()));
}

// The settings files of a folder: its YAML files with segments and classes, those called settings.yml first
async function settingsFiles(files) {
  const found = [];
  for (const [path, file] of files) {
    if (!/\.ya?ml$/.test(path) || file.size > LARGEST_SETTINGS) continue;
    const text = await file.text();
    if (/^segments:/m.test(text) && /^classes:/m.test(text)) found.push(path);
  }
  const order = (path) => (path.endsWith("/settings.yml") ? 0 : 1) * 1000 + path.split("/").length;
  return found.sort((a, b) => order(a) - order(b) || a.localeCompare(b));
}

// Writes the settings and the files that they name, and no others: a model folder can hold gigabytes
async function openFolder(files, chosen) {
  const known = await settingsFiles(files);
  const settings = chosen ?? known[0];
  const top = settings?.split("/").slice(0, 3).join("/"); // the folder opened
  reopen = (path) => openFolder(files, path);
  chooser.innerHTML = known.map((path) => `<option value="${escape(path)}"${path === settings ? " selected" : ""}>${escape(path.slice(top.length + 1))}</option>`).join("");
  chooser.hidden = known.length < 2;
  openModel(async (python) => {
    if (!settings) throw new Error("The folder has no settings of simplefreight: a YAML file with periods, classes and segments.");
    await write(python.pyodide, settings, files.get(settings));
    const named = JSON.parse(python.explore.model_files(settings));
    const outside = named.filter((path) => !path.startsWith(`${top}/`));
    if (outside.length) {
      const base = settings.split("/").slice(0, -1);
      const relative = (parts, i = 0) => {
        while (base[i] === parts[i]) i++;
        return [...base.slice(i).map(() => ".."), ...parts.slice(i)].join("/");
      };
      const names = outside.map((path) => relative(path.split("/"))).join("\n");
      const advice = "Open the folder that holds them too: for a model in an AequilibraE project, the project folder.";
      throw new Error(`The settings read files outside the folder opened:\n${names}\n${advice}`);
    }
    const targets = `${settings.slice(0, settings.lastIndexOf("/"))}/targets.csv`;
    const wanted = [...named, targets].filter((path) => files.has(path));
    for (const path of wanted) await write(python.pyodide, path, files.get(path));
    // pandas needs pyarrow to read a Parquet table
    if (wanted.some((path) => path.endsWith(".parquet"))) {
      status.textContent = "Downloading pyarrow, for the Parquet tables…";
      await python.pyodide.loadPackage("pyarrow");
      python.explore.find_pyarrow();
    }
    return settings;
  });
}

// The files of a dropped folder by the path that the folder dialog would give them
async function droppedFiles(entries) {
  const files = new Map();
  const walk = async (entry) => {
    if (entry.isFile) {
      files.set(`/model${entry.fullPath}`, await new Promise((resolve, reject) => entry.file(resolve, reject)));
    } else if (!SKIPPED.has(entry.name)) {
      const reader = entry.createReader();
      const read = () => new Promise((resolve, reject) => reader.readEntries(resolve, reject));
      for (let batch = await read(); batch.length; batch = await read()) {
        for (const child of batch) await walk(child);
      }
    }
  };
  for (const entry of entries) await walk(entry);
  return files;
}

// The list of pages -----------------------------------------------------------------------------------------------------

const here = () => (model.titles[location.hash.slice(1)] ? location.hash.slice(1) : "overview");
const query = () => search.value.trim().toLowerCase();
const warningsOf = (node) => model.warnings.filter((w) => w.node === node);
const mentions = (text, words) => Boolean(words) && text.toLowerCase().includes(words);
const columnsOf = (node) => model.columns[node] ?? [];

// How many rows of a node's tables mention what is searched
function matches(node, words) {
  const rows = (model.tables[node] ?? []).flatMap((table) => table.rows);
  return [...rows, ...columnsOf(node)].filter((row) => mentions(row.name, words)).length;
}

function drawList() {
  const words = query();
  const node = here();
  const link = (id, title) => {
    const found = words ? matches(id, words) : 0;
    if (words && !found && !mentions(title, words)) return "";
    const count = warningsOf(id).length;
    const badge = count ? `<b class="count" title="${count} warning${count > 1 ? "s" : ""}">${count}</b>` : "";
    return `<a href="#${id}"${id === node ? ' aria-current="page"' : ""}><span>${escape(title)}</span>${found ? `<em>${found}</em>` : ""}${badge}</a>`;
  };
  const groups = Object.entries(model.groups).map(([label, nodes]) => {
    const links = nodes.map((id) => link(id, model.titles[id])).join("");
    return links && `<p>${label}</p>${links}`;
  });
  list.innerHTML = `${words ? "" : link("overview", "Overview")}${groups.join("") || '<p class="note">Nothing in the model matches.</p>'}`;
}

// The open page ---------------------------------------------------------------------------------------------------------

// A box that closes for the rest of the visit; the list keeps the warnings
function warningList(warnings, node) {
  if (!warnings.length || closed.has(node)) return "";
  const items = warnings.map((w) => {
    const text = `${node === "overview" ? `${escape(model.titles[w.node])}: ` : ""}<code>${escape(w.key)}</code> = ${escape(w.value)}: ${escape(w.message)}`;
    return `<li>${node === "overview" ? `<a class="alert-link fw-normal text-decoration-underline" href="#${w.node}">${text}</a>` : text}</li>`;
  });
  return `<div class="alert alert-warning alert-dismissible"><strong>${items.length} warning${items.length > 1 ? "s" : ""}</strong>
    <button type="button" class="btn-close" data-close="${node}" aria-label="Close"></button><ul class="mb-0">${items.join("")}</ul></div>`;
}

function tableHtml(table, words) {
  const isText = (value) => typeof value !== "number" && !/^[\d.]+%$/.test(value ?? "0%");
  const text = (value) => (isText(value) ? `<td class="text">${escape(value)}</td>` : `<td>${typeof value === "number" ? format(value) : (value ?? "–")}</td>`);
  const rows = table.rows.map((row) => `<tr class="${mentions(row.name, words) ? "match" : ""}"><th>${escape(row.name)}</th>${row.values.map(text).join("")}</tr>`);
  const head = table.columns.map((column, i) => `<th${table.rows.some((row) => isText(row.values[i])) ? ' class="text"' : ""}>${escape(column)}</th>`).join("");
  return `<section><h4>${escape(table.title)}</h4>${table.note ? `<p class="note">${escape(table.note)}</p>` : ""}
    <div class="table-scroll"><table class="coefficients"><thead><tr><th></th>${head}</tr></thead><tbody>${rows.join("")}</tbody></table></div></section>`;
}

function columnTable(node, words) {
  const rows = columnsOf(node).map((column) => {
    const uses = column.uses.map(([user, key]) => `<a href="#${user}" data-search="${escape(column.name)}">${escape(model.titles[user])}: <code>${escape(key)}</code></a>`);
    return `<tr class="${mentions(column.name, words) ? "match" : ""}"><th>${escape(column.name)}</th><td>${format(column.value)}</td><td class="uses">${uses.join("") || "–"}</td></tr>`;
  });
  return rows.length
    ? `<section><h4>Numeric columns, and what uses each</h4><div class="table-scroll"><table class="coefficients"><thead><tr><th>column</th><th>${node === "households" || node === "persons" ? "mean" : "total"}</th><th class="uses">used by</th></tr></thead><tbody>${rows.join("")}</tbody></table></div></section>`
    : "";
}

function drawTables(node) {
  const words = query();
  const tables = (model.tables[node] ?? []).map((table) => tableHtml(table, words)).join("");
  const empty = { households: "The settings name no households.", restrictions: "The settings have no bans or charges, and no class has a range." };
  const none = !tables && empty[node] ? `<p class="note">${empty[node]}</p>` : "";
  detail.querySelector("#explore-tables").innerHTML =
    (model.segments[node] || model.classes[node] ? "<h3>Values</h3>" : "") + (NOTES[node] ? `<p class="note">${NOTES[node]}</p>` : "") + none + `<div class="tables">${tables}${columnTable(node, words)}</div>`;
}

function show() {
  if (!model) return;
  drawList();
  const node = here();
  detail.oninput = detail.onclick = null;
  if (node === "overview") {
    detail.innerHTML = `<h2>Overview</h2><p class="note">The model starts from its lists. Each chain takes its decisions from left to right. Click any box, or a name in the list.</p><div class="explore-map">${map}</div>
      ${model.warnings.length ? warningList(model.warnings, node) : '<div class="alert alert-success">The checks found no warnings.</div>'}`;
    return;
  }
  const segment = model.segments[node];
  const isClass = node in model.classes;
  const about = segment ? `../concepts/${segment.chain}.html` : isClass ? DOCS.settings : DOCS[node];
  const of = segment?.class ? `, class ${escape(segment.class)}` : ""; // orders on demand have none
  const kind = segment ? ` <small>segment of ${segment.chain.replace("_", " ")}${of}</small>` : isClass ? " <small>vehicle class</small>" : "";
  detail.innerHTML = `<header class="step-head"><h2>${escape(model.titles[node])}${kind}</h2><a href="${about}" target="_blank">About ${segment ? "this chain" : isClass ? "classes" : "this file"}</a></header>
    ${warningList(warningsOf(node), node)}<div id="explore-vehicle"></div><div id="explore-tables"></div>`;
  if (segment) drawVehicle(detail.querySelector("#explore-vehicle"), node, segment, saved);
  if (model.classes[node]) drawClass(detail.querySelector("#explore-vehicle"), model.classes[node]);
  drawTables(node);
}

// Events ----------------------------------------------------------------------------------------------------------------

folder.addEventListener("click", () => load().catch(() => {})); // start loading while the folder is picked
folder.addEventListener("change", () => {
  const files = new Map([...folder.files].map((file) => [`/model/${file.webkitRelativePath}`, file]));
  folder.value = ""; // so that choosing the same folder again reads it again
  openFolder(files);
});
example.addEventListener("click", () => {
  chooser.hidden = true;
  openModel(async (python) => {
    python.pyodide.unpackArchive(await fetchBytes("mount_isa.zip"), "zip", { extractDir: "/model" });
    return "/model/freight/settings.yml";
  });
});
chooser.addEventListener("change", () => reopen(chooser.value));
addEventListener("dragover", (event) => event.preventDefault());
addEventListener("drop", (event) => {
  event.preventDefault();
  const entries = [...event.dataTransfer.items].map((item) => item.webkitGetAsEntry?.()).filter(Boolean);
  if (entries.some((entry) => entry.isDirectory)) droppedFiles(entries).then((files) => openFolder(files));
});
addEventListener("hashchange", () => {
  if (!model) return;
  show();
  // On a narrow window the list is above the page
  const narrow = matchMedia("(max-width: 1000px)").matches;
  if (narrow || app.getBoundingClientRect().top < 0) (narrow ? detail : app).scrollIntoView();
});
search.addEventListener("input", () => {
  if (!model) return;
  drawList();
  if (here() !== "overview") drawTables(here());
});
app.addEventListener("click", (event) => {
  const close = event.target.closest("[data-close]");
  if (close) {
    closed.add(close.dataset.close);
    close.parentElement.remove();
    return;
  }
  const link = event.target.closest("a[data-search]");
  if (link) search.value = link.dataset.search;
});

startTooltips();
