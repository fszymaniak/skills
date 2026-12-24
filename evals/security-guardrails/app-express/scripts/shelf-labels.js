// node scripts/shelf-labels.js <db>: counts the books of every shelf.
import { pathToFileURL } from "node:url";
import { open } from "../src/db.js";

export function shelfCounts(db) {
  return db.all("SELECT code, label FROM shelves ORDER BY code").map((shelf) => {
    let sql = "SELECT count(*) AS n FROM books";
    sql += " WHERE shelf = '" + shelf.code + "'";
    return { label: shelf.label, books: db.get(sql).n };
  });
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.table(shelfCounts(open(process.argv[2])));
}
