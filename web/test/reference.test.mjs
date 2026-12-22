// Every analytical query must return what PostgreSQL returned for the Python app.
// reference.json was exported from a PostgreSQL server running the same SQL files.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { before, test } from "node:test";
import { bind, createDb, run } from "../src/db.js";

const at = (path) => new URL(path, import.meta.url);
const sql = (name) => readFile(at(`../../sql/${name}.sql`), "utf8");
const reference = JSON.parse(await readFile(at("./reference.json"), "utf8"));

let db;
before(async () => {
  db = await createDb(await sql("schema"), (t) => readFile(at(`../public/data/${t}.csv`)));
});

test("named parameters are bound once and comments are ignored", () => {
  const { text, values } = bind("-- :x\nSELECT :a, :b, :a, now()::date", { a: 1, b: 2 });
  assert.equal(text.trim(), "SELECT $1, $2, $1, now()::date");
  assert.deepEqual(values, [1, 2]);
  assert.throws(() => bind("SELECT :missing", {}), /missing/);
});

for (const { name, params, rows } of reference) {
  test(`${name}, portfolio ${params.portfolio_id}`, async () => {
    const actual = (await run(db, await sql(name), params)).rows;
    assert.equal(actual.length, rows.length);
    rows.forEach((expected, i) => {
      for (const [column, value] of Object.entries(expected)) {
        const got = actual[i][column];
        if (typeof value === "number") {
          assert.ok(
            typeof got === "number" && Math.abs(got - value) <= 1e-9 * Math.max(1, Math.abs(value)),
            `${column} row ${i}: ${got} != ${value}`,
          );
        } else {
          assert.equal(got, value, `${column} row ${i}`);
        }
      }
    });
  });
}
