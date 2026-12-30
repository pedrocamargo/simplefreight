// The charts of a segment's example vehicle, with its controls, and that of a vehicle class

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

// The factor on the odds of a customer by the minutes to it
function decay(part, segment, values, label, who = "a customer") {
  const { time, time_to_end: toEnd, charge } = segment.choice;
  const x = range(41);
  const series =
    toEnd === undefined
      ? [{ name: who, at: (m) => time * m }]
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

// Services --------------------------------------------------------------------------------------------------------------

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

const services = {
  inputs: (segment) => [
    number("minutes", "minutes between stops", 10, 1, 60, 1),
    ...(segment.choice.charge === undefined ? [] : [number("charge", "daily charge of a zone", segment.daily_charge || 10, 0, Math.max(50, 2 * segment.daily_charge), 1)]),
  ],
  note: "An example, not a forecast: every trip of this vehicle takes the same minutes, as the page doesn't read the skims.",
  cards: () => [
    card("day", "How many stops it makes"),
    card("on", "Go on or end the day", "The chance to make another stop after one, by the hours since the start"),
    card("decay", "Next customer", "The factor on the odds of a customer, by the minutes to it"),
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

// Goods and parcels -----------------------------------------------------------------------------------------------------

// The most stops of a tour with the same minutes to and between all its stops, and which limit it meets
function fullTour(segment, base, between) {
  const fit = Math.floor((60 * segment.max_hours - 2 * base + between) / (between + segment.stop_minutes) + 1e-9);
  return { stops: Math.max(0, Math.min(segment.max_stops, fit)), limit: fit < segment.max_stops ? "max_hours" : "max_stops" };
}

// The segment as it is for a firm, whose number of stops a tour may be its own, with its stops within `stop_hours`, or
// for a gig worker with hours of their own
function ofFirm(segment, values) {
  const most = segment.rounds ? values.most : segment.max_stops;
  const { stop_minutes: minutes, stop_hours: hours = Infinity } = segment;
  const longest = segment.hours ? values.hours : segment.max_hours;
  return { ...segment, max_stops: most, max_hours: longest, stop_minutes: Math.min(minutes, (60 * hours) / most) };
}

function hoursInput({ hours }) {
  const usual = hours.reduce((best, next) => (next[1] > best[1] ? next : best))[0];
  return number("hours", "hours of the worker", usual, hours[0][0], hours.at(-1)[0], 0.5);
}

// The orders of each hour, beside a number for the gig workers who are out in it
function byHour(part, segment, name, workers) {
  const series = [
    { name: "orders", color: BLUE, values: segment.orders },
    { name, color: ORANGE, values: workers },
  ];
  const text = (h) => `${h}:00`;
  part("day").innerHTML =
    charts.legend(series) + charts.lines({ x: range(24), series, label: "clock hour", tickText: text, ends: false, width: chartWidth(part("day")) });
}

function roundInput({ rounds }) {
  const total = rounds.reduce((sum, [, share]) => sum + share, 0);
  const mean = rounds.reduce((sum, [stops, share]) => sum + stops * share, 0) / total;
  return number("most", "most stops of its tours", rounds.reduce((best, [stops]) => (Math.abs(stops - mean) < Math.abs(best - mean) ? stops : best), rounds[0][0]), rounds[0][0], rounds.at(-1)[0], 1);
}

// The tours from a base: a firm with deliveries, or a parcel depot. `chosen` is who is chosen by the time to it, if any;
// a worker with `home` comes from there to the base, and goes back there from the last stop
function rounds(owner, things, chosen, home = false) {
  // Half of the minutes to the first stop and from the last
  const reach = (values) => values.base + (home ? values.home / 2 : 0);
  // Gig workers with orders also start where these are picked up
  const to = (segment) => (segment.orders ? "place where they start" : chosen.to);
  return {
    inputs: (segment) => [
      ...(home ? [number("home", `minutes from home to the ${owner}`, 10, 1, 120, 1)] : []),
      number("base", home ? `minutes from the ${owner} to the stops, and then home` : `minutes from the ${owner}`, 15, 1, 120, 1),
      number("between", "minutes between stops", 5, 0.5, 60, 0.5),
      number("stops", `${things} of the ${owner}`, Math.max(1, Math.round(segment.largest)), 1, Math.max(100, Math.ceil(2 * segment.largest)), 1),
      ...(segment.rounds ? [roundInput(segment)] : []),
      ...(segment.hours ? [hoursInput(segment)] : []),
    ],
    note: `An example, not a forecast: every stop is as far from the ${owner} and from the next, as the page doesn't read the skims. The example starts with the most ${things} that a ${owner} is likely to have.`,
    cards: (segment) => [
      card("tour", "A full tour", segment.orders ? "Of parcels alone: orders come first" : ""),
      ...(segment.orders ? [card("day", "Orders and workers through the day", "Parcels fill the time that the orders leave")] : []),
      card("fit", "Stops of a full tour", `By the minutes between stops, at the same distance from the ${owner}`),
      ...(segment.rounds ? [card("rounds", "Which firms have long tours", "The share of the firms by the most stops of their tours")] : []),
      ...(chosen ? [card("decay", chosen.title, `The factor on the odds of ${chosen.who}, by its free-flow minutes to the ${to(segment)}`)] : []),
      card("start", "When it starts"),
    ],
    draw(part, all, values) {
      const segment = ofFirm(all, values);
      const { stops, limit } = fullTour(segment, reach(values), values.between);
      if (stops) {
        const minutes = [2 * reach(values), (stops - 1) * values.between, stops * segment.stop_minutes];
        const total = minutes.reduce((a, b) => a + b, 0);
        const names = [home ? `to the ${owner}, the stops and home` : `to and from the ${owner}`, "between stops", "at stops"];
        const series = names.map((name, i) => ({ name, color: [ORANGE, GREEN, BLUE][i], values: [minutes[i] / total] }));
        part("tour").innerHTML =
          facts([
            ["Stops", format(stops)],
            ["Hours", hoursText(total / 60)],
            ["Limited by", `<code>${limit}</code>`],
            [home ? `Workers for the ${things} of the ${owner}, at least` : `Tours of the ${owner}, at least`, format(Math.ceil(values.stops / stops))],
          ]) + charts.stacked(["time of the tour"], series);
      } else {
        part("tour").innerHTML = '<p class="warning">Too far: no tour gets there and back within max_hours.</p>';
      }
      const x = range(61).map((i) => Math.max(0.5, i / 2));
      part("fit").innerHTML = charts.lines({
        x,
        series: [{ name: "stops", color: BLUE, values: x.map((m) => fullTour(segment, reach(values), m).stops) }],
        label: "minutes between stops",
        mark: values.between,
        width: chartWidth(part("fit")),
      });
      if (segment.rounds) {
        const shares = Object.fromEntries(segment.rounds);
        const total = segment.rounds.reduce((sum, [, share]) => sum + share, 0);
        part("rounds").innerHTML = charts.columns(range(segment.rounds.at(-1)[0]).map((i) => (shares[i + 1] ?? 0) / total), {
          first: 1,
          label: "most stops of a tour",
          width: chartWidth(part("rounds")),
          tip: (n, share) => `Up to ${n} stop${n > 1 ? "s" : ""}: ${percent(share)} of the firms`,
        });
      }
      if (chosen) decay(part, segment, values, `free-flow minutes to the ${to(segment)}`, chosen.who);
      if (segment.orders) byHour(part, segment, "workers at work", segment.at_work);
      startHours(part, segment);
    },
  };
}

// On demand -------------------------------------------------------------------------------------------------------------

const onDemand = {
  inputs: () => [number("pickup", "minutes to the pick-up", 5, 0, 60, 1), number("door", "minutes to the door", 8, 0, 60, 1)],
  note: "An example, not a forecast: every order takes the same minutes, as the page doesn't read the skims.",
  cards: () => [
    card("order", "An order, with a gig worker who is free"),
    card("day", "Orders and gig workers through the day", "The orders of each hour, and how many the workers who are out could bring, one after another"),
    card("decay", "Who sends an order", "The factor on the odds of a sender, by its minutes to the customer"),
  ],
  draw(part, segment, values) {
    const minutes = [values.pickup, segment.pickup_minutes, values.door];
    const total = minutes.reduce((a, b) => a + b, 0);
    const each = total + segment.stop_minutes;
    const names = ["to the pick-up", "at the pick-up", "to the door"];
    part("order").innerHTML =
      facts([
        ["Minutes to the door", format(total)],
        ["Minutes that it may wait for a worker", format(Math.max(0, segment.max_minutes - total))],
        ["Orders that a worker brings in an hour", format(60 / each)],
      ]) +
      (total > segment.max_minutes
        ? '<p class="warning">Too far: no worker brings it within max_minutes.</p>'
        : charts.stacked(["time of the order"], names.map((name, i) => ({ name, color: [ORANGE, GREEN, BLUE][i], values: [minutes[i] / total] }))));
    byHour(part, segment, "what the workers could bring", segment.at_work.map((n) => (n * 60) / each));
    decay(part, segment, values, "minutes to the customer", "a sender");
  },
};

// Gig workers without parcels: when they are at work, and who works
const orderWorkers = {
  inputs: () => [],
  note: "The numbers expected, as the page doesn't run the model.",
  cards: () => [
    card("day", "Orders and workers through the day", "The orders of each hour, and the workers who are at work in it"),
    card("decay", "Who works", "The factor on the odds of a person, by the free-flow minutes from home to where they start"),
    card("start", "When they start"),
  ],
  draw(part, segment, values) {
    byHour(part, segment, "workers at work", segment.at_work);
    decay(part, segment, values, "free-flow minutes to where they start", "a person");
    startHours(part, segment);
  },
};

const EXAMPLES = {
  services,
  goods: rounds("firm", "deliveries", { title: "Who brings a delivery", who: "a supplier", to: "customer" }),
  parcels: rounds("depot", "parcels"),
  gig: rounds("depot", "parcels", { title: "Who works", who: "a person", to: "depot" }, true),
  on_demand: onDemand,
};

// A vehicle class -------------------------------------------------------------------------------------------------------

// The vehicles that a firm of each industry is expected to have, by its jobs
export function drawClass(root, data) {
  root.innerHTML = `<section class="sim-card"><h3>Vehicles of a firm, by its jobs</h3><p class="note">Expected numbers, for the industries with most vehicles of the class, up to the jobs that 99% of firms are below. Firms with a known number keep it.</p><div></div></section>`;
  const x = [...new Set(range(41).map((i) => Math.round(1 + (i * (data.largest - 1)) / 40)))];
  const series = data.industries.map(([name, level, power], i) => ({ name, color: charts.SERIES[i], values: x.map((jobs) => level * jobs ** power) }));
  const chart = root.querySelector(".sim-card > div");
  chart.innerHTML = charts.legend(series) + charts.lines({ x, series, label: "jobs of the firm", width: chartWidth(chart) });
}

// The page part ---------------------------------------------------------------------------------------------------------

const control = (v, value) => `<div class="variable" data-name="${v.name}"><span title="${escape(v.label)}">${escape(v.label)}</span>
  <input type="range" min="${v.min}" max="${v.max}" step="${v.step}" value="${value}" aria-label="${escape(v.label)}">
  <input type="number" min="${v.min}" step="any" value="${value}" aria-label="${escape(v.label)}"></div>`;

// Draws the example vehicle of a segment into `root`, keeping what was set in `saved`
export function drawVehicle(root, node, segment, saved) {
  const example = segment.chain === "gig" && segment.max_stops === undefined ? orderWorkers : EXAMPLES[segment.chain];
  const inputs = example.inputs(segment);
  if (!saved.has(node)) saved.set(node, {});
  const set = saved.get(node);
  const values = () => Object.fromEntries(inputs.map((v) => [v.name, set[v.name] ?? v.start]));
  const part = (id) => root.querySelector(`[data-card="${id}"] > div`);
  const draw = () => example.draw(part, segment, values());

  function build() {
    const now = values();
    const vehicle = `<div class="vehicle"><h3>Vehicle</h3>${inputs.map((v) => control(v, now[v.name])).join("")}
      <button type="button" class="btn btn-sm btn-outline-secondary mt-2" data-reset>Reset</button></div>`;
    root.innerHTML = `<p class="note">${example.note}</p><div class="step-grid"><div class="step-main">${example.cards(segment).join("")}</div>
      ${inputs.length ? vehicle : ""}</div>`;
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
