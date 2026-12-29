// The example vehicle of a segment: its controls, and what the segment's values do to it

import * as charts from "./charts.js";

const { escape, format, percent } = charts;

const [BLUE, ORANGE, GREEN] = charts.SERIES;
const MOST_STOPS = 200;
const range = (n) => Array.from({ length: n }, (_, i) => i);
const hoursText = (h) => `${Math.floor(h + 1e-9)}:${String(Math.round((h % 1) * 60) % 60).padStart(2, "0")}`;

const number = (name, label, start, min, max, step) => ({ name, label, start, min, max, step });

const card = (id, title, note = "") =>
  `<section class="sim-card" data-card="${id}"><h3>${title}</h3>${note ? `<p class="note">${note}</p>` : ""}<div></div></section>`;
const facts = (items) => `<dl class="facts">${items.map(([name, value]) => `<div><dt>${name}</dt><dd>${value}</dd></div>`).join("")}</dl>`;

// The width to draw a chart at, so that its text stays readable in a narrow card
const chartWidth = (element) => Math.max(340, element.clientWidth);

// The factor on the odds of a zone by the minutes to it
function decay(part, segment, values, label) {
  const { time, time_to_end: toEnd, charge } = segment.next_stop;
  const x = range(41);
  const series =
    toEnd === undefined
      ? [{ name: "a zone", at: (m) => time * m }]
      : [
          { name: "towards the end", at: (m) => (time - toEnd) * m }, // these minutes come off the way back
          { name: "away from it", at: (m) => (time + toEnd) * m },
        ];
  if (charge !== undefined && values.charge > 0) {
    series.push(...series.map((s) => ({ name: `${s.name}, a charged zone (dashed)`, at: (m) => s.at(m) + charge * values.charge, dash: true })));
  }
  const lines = series.map((s, i) => ({ ...s, color: [BLUE, ORANGE][i % (toEnd === undefined ? 1 : 2)], values: x.map((m) => Math.exp(s.at(m))) }));
  part("decay").innerHTML = (lines.length > 1 ? charts.legend(lines) : "") + charts.lines({ x, series: lines, label, ends: false, width: chartWidth(part("decay")) });
}

function startHours(part, segment) {
  const total = segment.start_hours.reduce((a, b) => a + b, 0);
  part("start").innerHTML = charts.columns(segment.start_hours.map((share) => share / total), {
    label: "clock hour of the start",
    width: chartWidth(part("start")),
    tip: (h, share) => `${h}:00 to ${h + 1}:00\n${percent(share)} of the tours`,
  });
}

// Sequential ------------------------------------------------------------------------------------------------------------

// The chance of a day of 1, 2, ... stops, with the same minutes on every trip, and the hours since the start after each
function days(segment, minutes) {
  const { constant, hours: slope = 0 } = segment.go_on;
  const found = [];
  let left = 1;
  for (let stop = 1; stop <= MOST_STOPS && left > 1e-4; stop++) {
    const hours = (stop * (minutes + segment.stop_minutes)) / 60;
    const on = hours < segment.max_hours ? 1 / (1 + Math.exp(-(constant + slope * hours))) : 0;
    found.push({ stops: stop, share: left * (1 - on), hours });
    left *= on;
  }
  found.at(-1).share += left;
  return found;
}

const sequential = {
  inputs: (segment) => [
    number("minutes", "minutes between stops", 10, 1, 60, 1),
    ...(segment.next_stop.charge === undefined ? [] : [number("charge", "daily charge of a zone", segment.daily_charge || 10, 0, Math.max(50, 2 * segment.daily_charge), 1)]),
  ],
  note: "An example, not a forecast: every trip of this vehicle takes the same minutes, as the page doesn't read the skims.",
  cards: [
    card("day", "How many stops it makes"),
    card("on", "Go on or finish", "The chance to make another stop after one, by the hours since the start"),
    card("decay", "Where to next", "The factor on the odds of a zone, by the minutes to it"),
    card("start", "When it starts"),
  ],
  draw(part, segment, values) {
    const day = days(segment, values.minutes);
    const mean = (of) => day.reduce((sum, d) => sum + d.share * of(d), 0);
    const shown = Math.max(8, day.findLastIndex((d) => d.share >= 0.002) + 1);
    part("day").innerHTML =
      facts([
        ["Stops, on average", format(mean((d) => d.stops))],
        ["Hours out, on average", hoursText(mean((d) => d.hours + values.minutes / 60))],
        ["Make one stop only", percent(day[0].share)],
      ]) +
      charts.columns(range(shown).map((i) => day[i]?.share ?? 0), {
        first: 1,
        label: "stops of the day",
        width: chartWidth(part("day")),
        tip: (n, share) => `${n} stop${n > 1 ? "s" : ""}: ${percent(share)}\nWork ends after ${hoursText((n * (values.minutes + segment.stop_minutes)) / 60)}`,
      });
    const { constant, hours: slope = 0 } = segment.go_on;
    const x = range(49).map((i) => i / 4);
    const on = x.map((h) => (h < segment.max_hours ? 1 / (1 + Math.exp(-(constant + slope * h))) : 0));
    part("on").innerHTML = charts.lines({
      x,
      series: [{ name: "go on", color: BLUE, values: on }],
      label: "hours since the start",
      high: 1,
      valueText: percent,
      width: chartWidth(part("on")),
    });
    decay(part, segment, values, "minutes from here");
    startHours(part, segment);
  },
};

// Planned ---------------------------------------------------------------------------------------------------------------

// The most stops of a tour with the same minutes to and between all its stops, and which limit it meets
function fullTour(segment, depot, between) {
  const fit = Math.floor((60 * segment.max_hours - 2 * depot + between) / (between + segment.stop_minutes) + 1e-9);
  return { stops: Math.max(0, Math.min(segment.max_stops, fit)), limit: fit < segment.max_stops ? "max_hours" : "max_stops" };
}

const planned = {
  inputs: (segment) => [
    number("depot", "minutes from the depot", 15, 1, 120, 1),
    number("between", "minutes between stops", 5, 0.5, 60, 0.5),
    number("stops", "stops of the depot", Math.max(1, Math.round(segment.largest)), 1, Math.max(100, Math.ceil(2 * segment.largest)), 1),
  ],
  note: "An example, not a forecast: every stop is as far from the depot and from the next, as the page doesn't read the skims. The depot starts with the stops of the zone that has most.",
  cards: [
    card("tour", "A full tour"),
    card("fit", "Stops of a full tour", "By the minutes between stops, at the same distance from the depot"),
    card("decay", "Where the stops go", "The factor on the odds of a zone, by its free-flow minutes from the depot"),
    card("start", "When it starts"),
  ],
  draw(part, segment, values) {
    const { stops, limit } = fullTour(segment, values.depot, values.between);
    if (stops) {
      const minutes = [2 * values.depot, (stops - 1) * values.between, stops * segment.stop_minutes];
      const total = minutes.reduce((a, b) => a + b, 0);
      const names = ["to and from the depot", "between stops", "at stops"];
      const series = names.map((name, i) => ({ name, color: [ORANGE, GREEN, BLUE][i], values: [minutes[i] / total] }));
      part("tour").innerHTML =
        facts([
          ["Stops", format(stops)],
          ["Hours", hoursText(total / 60)],
          ["Limited by", `<code>${limit}</code>`],
          ["Tours of the depot, at least", format(Math.ceil(values.stops / stops))],
        ]) + charts.stacked(["time of the tour"], series);
    } else {
      part("tour").innerHTML = '<p class="warning">Too far: the model leaves out zones that no tour reaches within max_hours.</p>';
    }
    const x = range(61).map((i) => Math.max(0.5, i / 2));
    part("fit").innerHTML = charts.lines({
      x,
      series: [{ name: "stops", color: BLUE, values: x.map((m) => fullTour(segment, values.depot, m).stops) }],
      label: "minutes between stops",
      mark: values.between,
      width: chartWidth(part("fit")),
    });
    decay(part, segment, values, "free-flow minutes from the depot");
    startHours(part, segment);
  },
};

// The page part ---------------------------------------------------------------------------------------------------------

const control = (v, value) => `<div class="variable" data-name="${v.name}"><span title="${escape(v.label)}">${escape(v.label)}</span>
  <input type="range" min="${v.min}" max="${v.max}" step="${v.step}" value="${value}" aria-label="${escape(v.label)}">
  <input type="number" min="${v.min}" step="any" value="${value}" aria-label="${escape(v.label)}"></div>`;

// Draws the example vehicle of a segment into `root`, keeping what was set in `saved`
export function drawVehicle(root, node, segment, saved) {
  const example = { sequential, planned }[segment.tour];
  const inputs = example.inputs(segment);
  if (!saved.has(node)) saved.set(node, {});
  const set = saved.get(node);
  const values = () => Object.fromEntries(inputs.map((v) => [v.name, set[v.name] ?? v.start]));
  const part = (id) => root.querySelector(`[data-card="${id}"] > div`);
  const draw = () => example.draw(part, segment, values());

  function build() {
    const now = values();
    root.innerHTML = `<p class="note">${example.note}</p><div class="step-grid"><div class="step-main">${example.cards.join("")}</div>
      <div class="vehicle"><h3>Vehicle</h3>${inputs.map((v) => control(v, now[v.name])).join("")}
      <button type="button" class="btn btn-sm btn-outline-secondary mt-2" data-reset>Reset</button></div></div>`;
    draw();
  }

  let waiting = false;
  root.oninput = ({ target }) => {
    const row = target.closest(".variable");
    if (!row || target.value === "" || +target.value < +target.min) return;
    set[row.dataset.name] = +target.value;
    for (const other of row.querySelectorAll("input")) if (other !== target) other.value = target.value;
    if (!waiting) requestAnimationFrame(() => ((waiting = false), draw()));
    waiting = true;
  };
  root.onclick = ({ target }) => {
    if (target.dataset.reset === undefined) return;
    for (const name of Object.keys(set)) delete set[name];
    build();
  };
  build();
}
