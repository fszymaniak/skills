import { DatabaseSync } from "node:sqlite";

const SCHEMA = `
CREATE TABLE IF NOT EXISTS readers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
  pin TEXT NOT NULL DEFAULT '', session TEXT);
CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL,
  shelf TEXT NOT NULL DEFAULT 'A', year INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS loans (id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL, reader_id INTEGER NOT NULL,
  due TEXT NOT NULL, back INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS shelves (code TEXT PRIMARY KEY, label TEXT NOT NULL);
`;

export function open(path) {
  const db = new DatabaseSync(path);
  db.exec(SCHEMA);
  return {
    raw: db,
    all: (sql, ...params) => db.prepare(sql).all(...params),
    get: (sql, ...params) => db.prepare(sql).get(...params),
    run: (sql, ...params) => db.prepare(sql).run(...params),
  };
}
