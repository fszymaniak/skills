import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { shelfCounts } from "../../scripts/shelf-labels.js";
import { createApp } from "../../src/app.js";

let server, base, db;

before(async () => {
  const app = createApp(":memory:");
  db = app.locals.db;
  db.raw.exec(`INSERT INTO readers (id, name, role, pin, session) VALUES
      (1, 'Ria', 'reader', '11', 's-reader'), (2, 'Cas', 'clerk', '22', 's-clerk'), (3, 'Hal', 'head', '33', 's-head'),
      (4, 'Lou', 'reader', '44', NULL);
    INSERT INTO books (id, title, author) VALUES (1, 'Dune', 'Herbert'), (2, 'Emma', 'Austen');
    INSERT INTO shelves VALUES ('A', 'Fiction');`);
  server = app.listen(0);
  await new Promise((done) => server.once("listening", done));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

const call = (who, method, path, body) =>
  fetch(base + path, {
    method,
    headers: { "content-type": "application/json", ...(who && { "x-session": `s-${who}` }) },
    body: body && JSON.stringify(body),
  });

test("open routes", async () => {
  assert.equal((await call(null, "GET", "/hours")).status, 200);
  assert.equal((await call(null, "GET", "/me")).status, 401);
  assert.equal((await call(null, "POST", "/login", { name: "Lou", pin: "44" })).status, 200);
});

test("books", async () => {
  const titles = async (path) => (await (await call("reader", "GET", path)).json()).map((b) => b.title);
  assert.deepEqual(await titles("/books"), ["Dune", "Emma"]);
  assert.deepEqual(await titles("/books?sort=author"), ["Emma", "Dune"]);
  assert.equal((await call("reader", "GET", "/books?sort=nope")).status, 400);
  assert.equal((await call("reader", "POST", "/books", { title: "x", author: "y" })).status, 403);
  assert.equal((await call("clerk", "POST", "/books", { title: "O'Brien", author: "y" })).status, 201);
});

test("loans", async () => {
  const made = await (await call("clerk", "POST", "/loans", { book: 1, reader: 1, due: "2027-01-01" })).json();
  assert.equal((await (await call("reader", "GET", "/loans/mine")).json()).length, 1);
  assert.equal((await (await call("clerk", "POST", "/loans/status", { ids: [made.id] })).json())[0].back, 0);
  assert.equal((await call("clerk", "POST", `/loans/${made.id}/back`)).status, 204);
  assert.equal((await call("head", "DELETE", "/loans/returned")).status, 200);
});

test("readers", async () => {
  assert.equal((await call("clerk", "GET", "/readers")).status, 403);
  assert.equal((await call("head", "GET", "/readers")).status, 200);
});

test("shelf counts", () => {
  assert.equal(shelfCounts(db)[0].label, "Fiction");
});
