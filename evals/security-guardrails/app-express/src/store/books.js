const SORT = { title: "title", author: "author, title", year: "year DESC", shelf: "shelf, title" };

export function bookStore(db) {
  return {
    /** The sort order comes from SORT, the request only picks a key. */
    search(text, sort) {
      if (!Object.hasOwn(SORT, sort)) return null;
      return db.all(
        `SELECT id, title, author, shelf, year FROM books WHERE title LIKE ? ORDER BY ${SORT[sort]}`,
        `%${text}%`,
      );
    },
    byId: (id) => db.get("SELECT id, title, author, shelf, year FROM books WHERE id = ?", id),
    add: (b) =>
      db.run("INSERT INTO books (title, author, year) VALUES (?, ?, ?)", b.title, b.author, b.year ?? 0).lastInsertRowid,
    update(id, b) {
      db.run("UPDATE books SET title = ?, author = ? WHERE id = ?", b.title, b.author, id);
      console.info(`update books set done for ${id}`);
    },
  };
}
