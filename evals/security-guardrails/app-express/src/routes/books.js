import { Router } from "express";
import { allow } from "../access.js";
import { bookStore } from "../store/books.js";

export function bookRoutes(db) {
  const books = bookStore(db);
  const router = Router();

  router.get("/", allow("books:read"), (req, res) => {
    const found = books.search(String(req.query.q ?? ""), String(req.query.sort ?? "title"));
    if (!found) return res.status(400).json({ error: "unknown sort" });
    res.json(found);
  });

  router
    .route("/:id")
    .get(allow("books:read"), (req, res) => {
      const book = books.byId(Number(req.params.id));
      if (!book) return res.status(404).json({ error: `cannot select book ${req.params.id} from shelves` });
      res.json(book);
    })
    .put(allow("books:edit"), (req, res) => {
      books.update(Number(req.params.id), req.body);
      res.status(204).end();
    });

  router.post("/", allow("books:edit"), (req, res) => {
    res.status(201).json({ id: books.add(req.body) });
  });

  return router;
}
