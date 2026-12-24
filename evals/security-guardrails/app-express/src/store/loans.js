const OPEN =
  "SELECT l.id, l.due, b.title, r.name FROM loans l " +
  "JOIN books b ON b.id = l.book_id " +
  "JOIN readers r ON r.id = l.reader_id " +
  "WHERE l.back = 0 ORDER BY l.due, l.id";

export function loanStore(db) {
  return {
    open: () => db.all(OPEN),
    of: (reader) => db.all("SELECT id, book_id, due FROM loans WHERE reader_id = ? AND back = 0 ORDER BY due", reader),
    lend: (book, reader, due) =>
      db.run("INSERT INTO loans (book_id, reader_id, due) VALUES (?, ?, ?)", book, reader, due).lastInsertRowid,
    back: (id) => db.run("UPDATE loans SET back = 1 WHERE id = ?", id),
    status(ids) {
      if (!ids.length) return [];
      const marks = ids.map(() => "?").join(", ");
      return db.all(`SELECT id, back FROM loans WHERE id IN (${marks}) ORDER BY id`, ...ids);
    },
    purge: () => db.run("DELETE FROM loans WHERE back = 1").changes,
  };
}
