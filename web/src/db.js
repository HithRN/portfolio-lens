// PostgreSQL in the browser (PGlite). Runs the same files in /sql as the
// Streamlit app, so both versions return the same numbers.
import { PGlite, types } from "@electric-sql/pglite";

// Parents before children, so the foreign keys hold while loading.
export const TABLES = [
  "portfolios", "securities", "prices", "holdings", "transactions", "benchmarks",
];

const parsers = {
  [types.NUMERIC]: Number,
  [types.INT8]: Number,
  [types.DATE]: (value) => value, // keep YYYY-MM-DD, no time-zone shifts
};

// The .sql files use :name parameters. PostgreSQL expects $1, $2, ...
export function bind(sql, params = {}) {
  const names = [];
  const text = sql
    .replace(/--.*$/gm, "")
    .replace(/(?<!:):([a-z_]\w*)/g, (_, name) => {
      if (!(name in params)) throw new Error(`Missing parameter: ${name}`);
      if (!names.includes(name)) names.push(name);
      return `$${names.indexOf(name) + 1}`;
    });
  return { text, values: names.map((name) => params[name]) };
}

export async function createDb(schemaSql, loadCsv, onProgress = () => {}) {
  const csvs = Object.fromEntries(
    await Promise.all(TABLES.map(async (t) => [t, await loadCsv(t)])),
  );
  const db = await PGlite.create();
  await db.exec(schemaSql);
  for (const table of TABLES) {
    onProgress(table);
    await db.query(`COPY ${table} FROM '/dev/blob' WITH (FORMAT csv, HEADER true)`, [], {
      blob: new Blob([csvs[table]]),
    });
  }
  await db.exec("ANALYZE");
  return db;
}

export async function run(db, sql, params) {
  const { text, values } = bind(sql, params);
  return db.query(text, values, { parsers });
}
