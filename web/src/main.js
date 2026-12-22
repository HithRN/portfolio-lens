import Plotly from "plotly.js-basic-dist-min";
import { createDb, run } from "./db.js";

const files = import.meta.glob("../../sql/*.sql", { query: "?raw", import: "default", eager: true });
const SQL = Object.fromEntries(
  Object.entries(files).map(([path, text]) => [path.split("/").pop().replace(".sql", ""), text]),
);

const $ = (selector) => document.querySelector(selector);
const main = $("#main");
let db;
let ref;
let state;
let renderId = 0;

// ---------------------------------------------------------------- formatting
const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const missing = (value) => value === null || value === undefined || Number.isNaN(value);
const number = (value, digits = 2) =>
  missing(value)
    ? "n/a"
    : value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const money = (value) => (missing(value) ? "n/a" : `${portfolio().base_currency} ${number(value)}`);
const pct = (value, digits = 2) => (missing(value) ? "n/a" : `${number(value * 100, digits)}%`);
const whole = (value) => number(value, 0);
const portfolio = () => ref.portfolios.find((p) => p.portfolio_id === state.portfolio_id);

// ---------------------------------------------------------------- components
const kpis = (items) =>
  `<dl class="kpis">${items
    .map(([label, value]) => `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`)
    .join("")}</dl>`;

function table(rows, columns) {
  if (!rows.length) return `<p class="note">Nothing to show for these filters.</p>`;
  const cols = columns ?? Object.keys(rows[0]).map((key) => [key, key]);
  const cls = (key, format) => (format || typeof rows[0][key] === "number" ? ' class="num"' : "");
  const head = cols.map(([key, label, f]) => `<th scope="col"${cls(key, f)}>${esc(label)}</th>`).join("");
  const body = rows
    .map((r) => `<tr>${cols
      .map(([key, , f]) => `<td${cls(key, f)}>${esc(f ? f(r[key]) : r[key])}</td>`)
      .join("")}</tr>`)
    .join("");
  return `<div class="table" tabindex="0" role="region" aria-label="Results table"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function download(rows, filename) {
  const keys = Object.keys(rows[0]);
  const cell = (v) => (/[",\n]/.test(v ?? "") ? `"${String(v).replace(/"/g, '""')}"` : (v ?? ""));
  const csv = [keys.join(","), ...rows.map((r) => keys.map((k) => cell(r[k])).join(","))].join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function wireDownload(id, rows, filename) {
  const button = $(id);
  if (!button) return;
  button.hidden = !rows.length;
  button.onclick = () => download(rows, filename);
}

const BLUE = "#1d4e6b";
const ORANGE = "#c0732a";
function chart(id, traces, layout = {}) {
  const el = $(id);
  if (!traces.some((t) => t.x.length)) {
    el.outerHTML = `<p class="note">Nothing to show for these filters.</p>`;
    return;
  }
  Plotly.newPlot(el, traces, {
    margin: { l: 10, r: 16, t: 10, b: 34 },
    font: { family: 'system-ui, "Segoe UI", Arial, sans-serif', size: 12, color: "#1b2329" },
    legend: { orientation: "h", y: 1.14 },
    hovermode: "closest",
    ...layout,
    xaxis: { gridcolor: "#e9edef", automargin: true, ...layout.xaxis },
    yaxis: { gridcolor: "#e9edef", automargin: true, zerolinecolor: "#b9c3c9", ...layout.yaxis },
  }, { displayModeBar: false, responsive: true });
}

const line = (rows, y, name, color, dash) => ({
  x: rows.map((r) => r.date), y: rows.map((r) => r[y]),
  type: "scatter", mode: "lines", name, line: { color, width: 2, dash },
});

function weights(id, rows) {
  const sorted = [...rows].sort((a, b) => a.weight - b.weight);
  chart(id, [{
    type: "bar", orientation: "h", marker: { color: BLUE },
    x: sorted.map((r) => r.weight), y: sorted.map((r) => r.category),
    text: sorted.map((r) => pct(r.weight, 1)), textposition: "auto", hoverinfo: "y+text",
  }], { xaxis: { tickformat: ".0%" } });
}

// --------------------------------------------------------------------- pages
const params = () => ({ ...state, as_of_date: state.end_date, top_n: 10 });
const query = async (name) => (await run(db, SQL[name], params())).rows;
const title = (text, sub) => `<h1>${esc(text)}</h1><p class="sub">${esc(sub)}</p>`;

const pages = {
  overview: {
    label: "Overview",
    filters: ["benchmark_name"],
    async load() {
      const names = ["portfolio_value", "performance", "benchmark_comparison", "concentration", "turnover", "allocation", "top_holdings"];
      const out = {};
      for (const name of names) out[name] = await query(name);
      return out;
    },
    draw(d) {
      const p = portfolio();
      main.innerHTML = `${title(p.portfolio_name, `${p.portfolio_type}, ${p.base_currency}, ${state.start_date} to ${state.end_date}`)}
        ${kpis([
          ["Portfolio value", money(d.portfolio_value[0].portfolio_value)],
          ["Growth in value*", pct(d.performance.at(-1)?.cumulative_return)],
          ["Benchmark return", pct(d.benchmark_comparison.at(-1)?.benchmark_cumulative_return)],
          ["Largest holding", pct(d.concentration[0].largest_position_weight)],
          ["Turnover", pct(d.turnover[0].turnover)],
        ])}
        <div class="two">
          <section><h2>Portfolio value</h2><div class="chart" id="value"></div></section>
          <section><h2>Growth in value* against benchmark</h2><div class="chart" id="bench"></div></section>
        </div>
        <p class="note">* Includes money added to or taken out of the portfolio, so it is not an investment return. See profit and loss on the Analytics page.</p>
        <h2>Asset allocation</h2><div class="chart" id="alloc"></div>
        <h2>Top 10 holdings</h2>
        ${table(d.top_holdings, [["rank", "Rank"], ["ticker", "Ticker"], ["security_name", "Security"], ["sector", "Sector"], ["close_price", "Price", money], ["market_value", "Market value", money], ["weight", "Weight", pct]])}
        <button id="csv">Download CSV</button>`;
      chart("#value", [line(d.performance, "portfolio_value", "Value", BLUE)]);
      chart("#bench", [
        line(d.benchmark_comparison, "portfolio_cumulative_return", "Portfolio", BLUE),
        line(d.benchmark_comparison, "benchmark_cumulative_return", state.benchmark_name, ORANGE, "dash"),
      ], { yaxis: { tickformat: ".0%" } });
      weights("#alloc", d.allocation.filter((r) => r.dimension === "Asset Class"));
      wireDownload("#csv", d.top_holdings, `top_holdings_${state.portfolio_id}.csv`);
    },
  },

  analytics: {
    label: "Analytics",
    filters: ["threshold"],
    async load() {
      const out = {};
      for (const name of ["allocation", "concentration", "sector_concentration", "turnover", "pnl"]) out[name] = await query(name);
      return out;
    },
    draw(d) {
      const c = d.concentration[0];
      const t = d.turnover[0];
      const sum = (key) => d.pnl.reduce((total, r) => total + r[key], 0);
      const cost = sum("cost_basis");
      main.innerHTML = `${title("Portfolio analytics", `${portfolio().portfolio_name}, as of ${state.end_date}`)}
        <h2>Concentration</h2>
        ${kpis([
          [`Largest position${c.largest_position_ticker ? ` (${c.largest_position_ticker})` : ""}`, pct(c.largest_position_weight)],
          ["Top 5 weight", pct(c.top5_weight)], ["Top 10 weight", pct(c.top10_weight)], ["Positions", whole(c.position_count)],
        ])}
        <div class="two">
          <section><h2>Weight by sector</h2><div class="chart" id="sector"></div></section>
          <section><h2>Sectors above ${pct(state.threshold, 0)}</h2>${table(d.sector_concentration, [["sector", "Sector"], ["market_value", "Market value", money], ["weight", "Weight", pct]])}</section>
        </div>
        <h2>Turnover</h2>
        ${kpis([["Turnover", pct(t.turnover)], ["Bought", money(t.buy_notional)], ["Sold", money(t.sell_notional)], ["Average portfolio value", money(t.average_portfolio_value)]])}
        <h2>Profit and loss (weighted-average cost)</h2>
        ${kpis([["Unrealised", money(sum("unrealized_pnl"))], ["Realised, on positions still held", money(sum("realized_pnl"))], ["Return on cost", pct(cost ? sum("unrealized_pnl") / cost : null)]])}
        ${table(d.pnl, [["ticker", "Ticker"], ["security_name", "Security"], ["current_qty", "Quantity", number], ["avg_cost", "Average cost", money], ["latest_price", "Price", money], ["market_value", "Market value", money], ["unrealized_pnl", "Unrealised", money], ["realized_pnl", "Realised", money]])}
        <button id="csv">Download CSV</button>`;
      weights("#sector", d.allocation.filter((r) => r.dimension === "Sector"));
      wireDownload("#csv", d.pnl, `pnl_${state.portfolio_id}.csv`);
    },
  },

  security: {
    label: "Securities",
    filters: ["security_id"],
    async load() {
      const out = {};
      for (const name of ["security_drilldown", "price_history", "security_transactions"]) out[name] = await query(name);
      return out;
    },
    draw(d) {
      const s = d.security_drilldown[0];
      main.innerHTML = `${title(`${s.ticker}: ${s.security_name}`, `${s.asset_class}, ${s.sector}, ${s.country}`)}
        ${kpis([["Quantity held", number(s.quantity)], ["Latest price", money(s.latest_price)], ["Market value", money(s.market_value)], ["Portfolio weight", pct(s.portfolio_weight)]])}
        <h2>Price history</h2><div class="chart" id="price"></div>
        <h2>Trades in this portfolio</h2>
        ${table(d.security_transactions, [["transaction_date", "Date"], ["transaction_type", "Type"], ["quantity", "Quantity", number], ["price", "Price", money], ["notional", "Value", money]])}
        <button id="csv">Download CSV</button>`;
      chart("#price", [line(d.price_history, "close_price", "Close", BLUE)]);
      wireDownload("#csv", d.security_transactions, `trades_${state.portfolio_id}_${s.ticker}.csv`);
    },
  },

  transactions: {
    label: "Transactions",
    filters: [],
    async load() {
      return { monthly: await query("transactions"), list: await query("transaction_list") };
    },
    draw(d) {
      main.innerHTML = `${title("Transactions", `${portfolio().portfolio_name}, ${state.start_date} to ${state.end_date}`)}
        <h2>Bought and sold each month</h2><div class="chart" id="monthly"></div>
        <h2>${whole(d.list.length)} transactions</h2>
        ${table(d.list, [["transaction_date", "Date"], ["ticker", "Ticker"], ["security_name", "Security"], ["asset_class", "Asset class"], ["transaction_type", "Type"], ["quantity", "Quantity", number], ["price", "Price", money], ["notional", "Value", money]])}
        <button id="csv">Download CSV</button>`;
      const bars = (key, name, color) => ({
        type: "bar", name, marker: { color },
        x: d.monthly.map((r) => r.month.slice(0, 7)), y: d.monthly.map((r) => r[key]),
      });
      chart("#monthly", [bars("buy_notional", "Bought", BLUE), bars("sell_notional", "Sold", ORANGE)],
        { barmode: "group", xaxis: { type: "category" } });
      wireDownload("#csv", d.list, `transactions_${state.portfolio_id}.csv`);
    },
  },

  sql: {
    label: "SQL",
    filters: ["threshold", "benchmark_name", "security_id"],
    async load() { return {}; },
    draw() {
      const names = Object.keys(SQL).filter((n) => n !== "schema").sort();
      main.innerHTML = `${title("SQL behind the dashboard", `${names.length} queries, running on PostgreSQL inside your browser with the filters above.`)}
        <label for="pick">Query</label>
        <select id="pick">${names.map((n) => `<option>${n}</option>`).join("")}</select>
        <pre id="source" tabindex="0"></pre>
        <button id="go" class="primary">Run query</button>
        <div id="result" aria-live="polite"></div>
        <h2>Write your own</h2>
        <p class="note">Tables: portfolios, securities, prices, holdings, transactions, benchmarks. Reload the page to reset the data.</p>
        <label for="own">SQL</label>
        <textarea id="own" spellcheck="false">SELECT s.sector, COUNT(*) AS trades
FROM transactions t
JOIN securities s ON s.security_id = t.security_id
GROUP BY s.sector
ORDER BY trades DESC;</textarea>
        <button id="goOwn" class="primary">Run SQL</button>
        <div id="ownResult" aria-live="polite"></div>`;
      const show = async (target, work) => {
        const started = performance.now();
        try {
          const rows = (await work()).rows;
          const ms = Math.round(performance.now() - started);
          $(target).innerHTML = `<p class="note">${whole(rows.length)} rows in ${ms} ms${rows.length > 200 ? ", first 200 shown" : ""}</p>${table(rows.slice(0, 200))}`;
        } catch (error) {
          $(target).innerHTML = `<p class="error">${esc(error.message)}</p>`;
        }
      };
      const pick = $("#pick");
      const source = () => {
        $("#source").textContent = SQL[pick.value];
        $("#result").innerHTML = "";
      };
      pick.onchange = source;
      source();
      $("#go").onclick = () => show("#result", () => run(db, SQL[pick.value], params()));
      $("#goOwn").onclick = () => show("#ownResult", () => run(db, $("#own").value));
    },
  },
};

// ------------------------------------------------------------------- filters
const options = (items, selected) =>
  items.map(([value, label]) => `<option value="${esc(value)}"${value === selected ? " selected" : ""}>${esc(label)}</option>`).join("");

async function loadSecurities() {
  ref.securities = (await run(db, `SELECT DISTINCT s.security_id, s.ticker, s.security_name
    FROM holdings h JOIN securities s ON s.security_id = h.security_id
    WHERE h.portfolio_id = :portfolio_id ORDER BY s.ticker`, state)).rows;
  if (!ref.securities.some((s) => s.security_id === state.security_id)) {
    state.security_id = ref.securities[0].security_id;
  }
}

function drawFilters(page) {
  const date = (key, label) =>
    `<label>${label}<input type="date" name="${key}" value="${state[key]}" min="${ref.min}" max="${ref.max}" required /></label>`;
  const extra = {
    benchmark_name: () => `<label>Benchmark<select name="benchmark_name">${options(ref.benchmarks.map((b) => [b, b]), state.benchmark_name)}</select></label>`,
    threshold: () => `<label><span>Sector threshold: <output>${pct(state.threshold, 0)}</output></span><input type="range" name="threshold" min="0" max="50" value="${Math.round(state.threshold * 100)}" /></label>`,
    security_id: () => `<label>Security<select name="security_id">${options(ref.securities.map((s) => [s.security_id, `${s.ticker}: ${s.security_name}`]), state.security_id)}</select></label>`,
  };
  const form = $("#filters");
  form.innerHTML = `<label>Portfolio<select name="portfolio_id">${options(ref.portfolios.map((p) => [p.portfolio_id, p.portfolio_name]), state.portfolio_id)}</select></label>
    ${date("start_date", "From")}${date("end_date", "To")}${page.filters.map((f) => extra[f]()).join("")}`;
  form.hidden = false;
}

async function onFilter(event) {
  const { name, value } = event.target;
  const end = $('[name="end_date"]');
  end.setCustomValidity("");
  if (!$("#filters").checkValidity()) return $("#filters").reportValidity();
  const next = { ...state };
  if (name === "threshold") next.threshold = Number(value) / 100;
  else if (name.endsWith("_id")) next[name] = Number(value);
  else next[name] = value;
  if (next.start_date > next.end_date) {
    end.setCustomValidity("The end date must be on or after the start date.");
    return end.reportValidity();
  }
  state = next;
  if (name === "portfolio_id") {
    await loadSecurities();
    drawFilters(current());
    $('[name="portfolio_id"]').focus();
  }
  if (current() !== pages.sql) await render();
}

// ------------------------------------------------------------------- routing
const current = () => pages[location.hash.slice(1)] ?? pages.overview;

async function render() {
  const id = ++renderId;
  const page = current();
  try {
    const data = await page.load();
    if (id !== renderId) return; // a newer filter change replaced this one
    page.draw(data);
  } catch (error) {
    main.innerHTML = `<p class="error">This page could not be calculated: ${esc(error.message)}</p>`;
  }
}

async function navigate() {
  const page = current();
  document.title = `${page.label} | PortfolioLens`;
  $("#nav").innerHTML = Object.entries(pages)
    .map(([key, p]) => `<a href="#${key}"${p === page ? ' aria-current="page"' : ""}>${p.label}</a>`).join("");
  drawFilters(page);
  await render();
}

async function start() {
  try {
    db = await createDb(SQL.schema, async (t) => {
      const response = await fetch(`/data/${t}.csv`);
      if (!response.ok) throw new Error(`could not download ${t}.csv`);
      return response.arrayBuffer();
    }, (t) => { $("#status").textContent = `Loading ${t} into PostgreSQL...`; });
    const rows = async (sql) => (await run(db, sql)).rows;
    const [range] = await rows("SELECT MIN(price_date) AS min, MAX(price_date) AS max FROM prices");
    ref = {
      ...range,
      portfolios: await rows("SELECT * FROM portfolios ORDER BY portfolio_id"),
      benchmarks: (await rows("SELECT DISTINCT benchmark_name AS b FROM benchmarks ORDER BY b")).map((r) => r.b),
    };
    state = {
      portfolio_id: ref.portfolios[0].portfolio_id, start_date: ref.min, end_date: ref.max,
      benchmark_name: ref.benchmarks[0], threshold: 0.2, security_id: null,
    };
    await loadSecurities();
  } catch (error) {
    main.innerHTML = `<p class="error">The database could not start: ${esc(error.message)}. Try reloading, or use a recent version of Chrome, Edge, Firefox or Safari.</p>`;
    return;
  }
  $("#filters").addEventListener("change", onFilter);
  $("#filters").addEventListener("input", (e) => {
    if (e.target.name === "threshold") e.target.parentElement.querySelector("output").textContent = `${e.target.value}%`;
  });
  $("#filters").addEventListener("submit", (e) => e.preventDefault());
  addEventListener("hashchange", navigate);
  await navigate();
}

start();
